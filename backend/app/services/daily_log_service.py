from datetime import date as date_type
from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import (
    DailyLogEntry,
    DailyLogIngredient,
    FoodItem,
    MealType,
    SavedMeal,
)
from app.schemas.daily_log import (
    DailyLogIngredientCreate,
    DailyLogIngredientResponse,
    DailyLogResponse,
    MealBlock,
    MealBlockTotals,
)
from app.services.nutrition_snapshot import compute_snapshot


def _zero_totals() -> MealBlockTotals:
    return MealBlockTotals(calories=0, protein_g=0, carbs_g=0, fat_g=0, fiber_g=0)


def _sum_totals(ingredients: list[DailyLogIngredient]) -> MealBlockTotals:
    """Sum the macros displayed in the day view header. Micros are queried
    separately via NutritionService when the user wants the full breakdown."""
    totals = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0}
    for i in ingredients:
        for key in totals:
            val = getattr(i, key)
            if val is not None:
                totals[key] += float(val)
    return MealBlockTotals(**totals)


class DailyLogService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def get_day(self, target_date: date_type) -> DailyLogResponse:
        """Return the full day view: four meal blocks plus daily totals.

        Empty blocks are still returned with entry_id=None so the iOS day
        view can render the four-block layout uniformly.
        """
        result = await self.db.execute(
            select(DailyLogEntry)
            .options(
                selectinload(DailyLogEntry.ingredients)
                .selectinload(DailyLogIngredient.food_item)
            )
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date == target_date,
            )
        )
        entries = {e.meal_type: e for e in result.scalars().all()}

        blocks: list[MealBlock] = []
        day_total = {"calories": 0.0, "protein_g": 0.0, "carbs_g": 0.0, "fat_g": 0.0, "fiber_g": 0.0}
        for mt in MealType:
            entry = entries.get(mt)
            ingredients = entry.ingredients if entry else []
            block_totals = _sum_totals(ingredients)
            for k in day_total:
                day_total[k] += getattr(block_totals, k)
            blocks.append(
                MealBlock(
                    meal_type=mt,
                    entry_id=entry.id if entry else None,
                    ingredients=[
                        DailyLogIngredientResponse.model_validate(i) for i in ingredients
                    ],
                    totals=block_totals,
                )
            )

        completed_entries = [e for e in entries.values() if e.completed]
        completion_times = [
            e.completed_at for e in completed_entries if e.completed_at is not None
        ]

        return DailyLogResponse(
            date=target_date,
            blocks=blocks,
            totals=MealBlockTotals(**day_total),
            completed=bool(completed_entries),
            completed_at=max(completion_times) if completion_times else None,
        )

    async def add_ingredients(
        self,
        target_date: date_type,
        meal_type: MealType,
        items: list[DailyLogIngredientCreate],
        commit: bool = True,
    ) -> DailyLogResponse:
        """Append ingredients to the (date, meal_type) block, creating the
        DailyLogEntry on first use.

        commit=False flushes instead of committing, so a caller that needs
        the write to share a transaction with other changes (the agent's
        approve flow) can commit them together.
        """
        if not items:
            return await self.get_day(target_date)

        await self.add_ingredient_rows(target_date, meal_type, items, commit=commit)
        return await self.get_day(target_date)

    async def add_ingredient_rows(
        self,
        target_date: date_type,
        meal_type: MealType,
        items: list[DailyLogIngredientCreate],
        commit: bool = True,
    ) -> list[DailyLogIngredient]:
        """Same write as add_ingredients, but returns the created rows
        (with ids) instead of the day view. Used by the agent's approve flow
        so a completed preview can point at the entry it created."""
        if not items:
            return []

        entry = await self._get_or_create_entry(target_date, meal_type)
        ingredients = await self._build_ingredients(items, entry.id)
        self.db.add_all(ingredients)
        if commit:
            await self.db.commit()
        else:
            await self.db.flush()
        return ingredients

    async def add_from_saved_meal(
        self,
        target_date: date_type,
        meal_type: MealType,
        saved_meal_id: int,
    ) -> DailyLogResponse:
        """Copy a saved meal's ingredients into the day's block.

        Per Architecture Principle 7, the saved meal's ingredients are
        copied — not referenced. Editing the template later does not affect
        this log entry. We re-snapshot nutrition from the *current* food
        item rather than copying the template's stored snapshot, so the
        log reflects the most recent food data at log time.
        """
        result = await self.db.execute(
            select(SavedMeal)
            .options(selectinload(SavedMeal.ingredients))
            .where(SavedMeal.id == saved_meal_id, SavedMeal.user_id == self.user_id)
        )
        saved_meal = result.scalar_one_or_none()
        if not saved_meal:
            raise HTTPException(status_code=404, detail="Saved meal not found")

        items = [
            DailyLogIngredientCreate(
                food_item_id=ing.food_item_id,
                amount_g=float(ing.amount_g),
                portion_label=ing.portion_label,
                portion_quantity=(
                    float(ing.portion_quantity) if ing.portion_quantity is not None else None
                ),
            )
            for ing in saved_meal.ingredients
        ]
        return await self.add_ingredients(target_date, meal_type, items)

    async def complete_day(self, target_date: date_type) -> DailyLogResponse:
        """Mark every entry on the date as completed.

        Returns 400 if the user has logged nothing for the date — there is
        nothing to complete and the rolling-average analysis would have
        nothing to count anyway.
        """
        result = await self.db.execute(
            select(DailyLogEntry).where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date == target_date,
            )
        )
        entries = list(result.scalars().all())
        if not entries:
            raise HTTPException(
                status_code=400,
                detail="Cannot complete a day with no logged ingredients",
            )
        now = datetime.now(timezone.utc)
        for e in entries:
            e.completed = True
            e.completed_at = now
        await self.db.commit()
        return await self.get_day(target_date)

    async def uncomplete_day(self, target_date: date_type) -> DailyLogResponse:
        """Reverse a prior complete_day on the date."""
        result = await self.db.execute(
            select(DailyLogEntry).where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date == target_date,
            )
        )
        for e in result.scalars().all():
            e.completed = False
            e.completed_at = None
        await self.db.commit()
        return await self.get_day(target_date)

    async def delete_entry(self, entry_id: int) -> None:
        """Delete a whole meal block (and its ingredients via cascade).

        We delete the *entry*, not individual ingredients — the iOS UI
        action is "clear this meal block".
        """
        result = await self.db.execute(
            select(DailyLogEntry).where(
                DailyLogEntry.id == entry_id,
                DailyLogEntry.user_id == self.user_id,
            )
        )
        entry = result.scalar_one_or_none()
        if not entry:
            raise HTTPException(status_code=404, detail="Log entry not found")
        await self.db.delete(entry)
        await self.db.commit()

    async def delete_ingredient(self, ingredient_id: int) -> None:
        """Remove a single ingredient from a meal block.

        If that was the last ingredient in the block, delete the entry
        too — an empty entry would still carry its `completed` flag and
        keep the day in the rolling-average analysis even though there
        is nothing left to count.
        """
        result = await self.db.execute(
            select(DailyLogIngredient)
            .join(DailyLogEntry, DailyLogIngredient.log_entry_id == DailyLogEntry.id)
            .where(
                DailyLogIngredient.id == ingredient_id,
                DailyLogEntry.user_id == self.user_id,
            )
        )
        ingredient = result.scalar_one_or_none()
        if not ingredient:
            raise HTTPException(status_code=404, detail="Log ingredient not found")

        parent_entry_id = ingredient.log_entry_id
        await self.db.delete(ingredient)
        await self.db.flush()

        remaining = await self.db.scalar(
            select(func.count())
            .select_from(DailyLogIngredient)
            .where(DailyLogIngredient.log_entry_id == parent_entry_id)
        )
        if remaining == 0:
            entry = await self.db.get(DailyLogEntry, parent_entry_id)
            if entry is not None:
                await self.db.delete(entry)

        await self.db.commit()

    async def _get_or_create_entry(
        self, target_date: date_type, meal_type: MealType
    ) -> DailyLogEntry:
        result = await self.db.execute(
            select(DailyLogEntry).where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date == target_date,
                DailyLogEntry.meal_type == meal_type,
            )
        )
        entry = result.scalar_one_or_none()
        if entry:
            return entry
        entry = DailyLogEntry(
            user_id=self.user_id, date=target_date, meal_type=meal_type
        )
        self.db.add(entry)
        await self.db.flush()  # need entry.id before building ingredients
        return entry

    async def _build_ingredients(
        self, items: list[DailyLogIngredientCreate], log_entry_id: int
    ) -> list[DailyLogIngredient]:
        food_ids = list({i.food_item_id for i in items})
        result = await self.db.execute(
            select(FoodItem).where(FoodItem.id.in_(food_ids))
        )
        foods = {f.id: f for f in result.scalars().all()}
        missing = set(food_ids) - foods.keys()
        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown food_item_id(s): {sorted(missing)}",
            )

        out = []
        for item in items:
            food = foods[item.food_item_id]
            snapshot = compute_snapshot(food, Decimal(str(item.amount_g)))
            out.append(
                DailyLogIngredient(
                    log_entry_id=log_entry_id,
                    food_item_id=item.food_item_id,
                    amount_g=Decimal(str(item.amount_g)),
                    portion_label=item.portion_label,
                    portion_quantity=(
                        Decimal(str(item.portion_quantity))
                        if item.portion_quantity is not None
                        else None
                    ),
                    **snapshot,
                )
            )
        return out
