from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import FoodItem, SavedMeal, SavedMealIngredient
from app.schemas.saved_meal import (
    SavedMealCreate,
    SavedMealIngredientCreate,
    SavedMealUpdate,
)
from app.services.nutrition_snapshot import compute_snapshot


class SavedMealService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def list_meals(self) -> list[SavedMeal]:
        result = await self.db.execute(
            select(SavedMeal)
            .options(selectinload(SavedMeal.ingredients).selectinload(SavedMealIngredient.food_item))
            .where(SavedMeal.user_id == self.user_id)
            .order_by(SavedMeal.created_at.desc())
        )
        return list(result.scalars().all())

    async def get_meal(self, meal_id: int) -> SavedMeal:
        result = await self.db.execute(
            select(SavedMeal)
            .options(selectinload(SavedMeal.ingredients).selectinload(SavedMealIngredient.food_item))
            .where(SavedMeal.id == meal_id, SavedMeal.user_id == self.user_id)
        )
        meal = result.scalar_one_or_none()
        if not meal:
            raise HTTPException(status_code=404, detail="Saved meal not found")
        return meal

    async def create_meal(self, payload: SavedMealCreate) -> SavedMeal:
        meal = SavedMeal(
            user_id=self.user_id,
            name=payload.name,
            description=payload.description,
        )
        meal.ingredients = await self._build_ingredients(payload.ingredients)
        self.db.add(meal)
        await self.db.commit()
        return await self.get_meal(meal.id)

    async def update_meal(self, meal_id: int, payload: SavedMealUpdate) -> SavedMeal:
        meal = await self.get_meal(meal_id)
        if payload.name is not None:
            meal.name = payload.name
        if payload.description is not None:
            meal.description = payload.description
        if payload.ingredients is not None:
            # Wholesale replacement keeps the API simple. Cascade delete on
            # the relationship clears the old rows.
            meal.ingredients = await self._build_ingredients(payload.ingredients)
        await self.db.commit()
        return await self.get_meal(meal_id)

    async def delete_meal(self, meal_id: int) -> None:
        meal = await self.get_meal(meal_id)
        await self.db.delete(meal)
        await self.db.commit()

    async def _build_ingredients(
        self, items: list[SavedMealIngredientCreate]
    ) -> list[SavedMealIngredient]:
        """Resolve food_item_ids and build SavedMealIngredient rows with
        a fresh nutrition snapshot for each."""
        if not items:
            return []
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
                SavedMealIngredient(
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
