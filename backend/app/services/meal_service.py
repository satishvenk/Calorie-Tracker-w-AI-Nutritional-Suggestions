from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import FoodItem, Meal, MealIngredient
from app.schemas.meal import MealCreate, MealIngredientCreate, MealUpdate


class MealService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def create_meal(self, meal_data: MealCreate) -> Meal:
        """Create a new meal."""
        meal = Meal(
            user_id=self.user_id,
            name=meal_data.name,
            notes=meal_data.notes,
            logged_at=meal_data.logged_at or datetime.now(ZoneInfo("UTC")),
        )
        self.db.add(meal)
        await self.db.flush()
        return await self.get_meal(meal.id)

    async def get_meal(self, meal_id: int) -> Meal | None:
        """Get a meal by ID with its ingredients."""
        result = await self.db.execute(
            select(Meal)
            .where(Meal.id == meal_id, Meal.user_id == self.user_id)
            .options(selectinload(Meal.ingredients).selectinload(MealIngredient.food_item))
        )
        return result.scalar_one_or_none()

    async def get_meals_for_date(self, target_date: date) -> list[Meal]:
        """Get all meals for a specific date."""
        start_of_day = datetime.combine(target_date, datetime.min.time(), tzinfo=ZoneInfo("UTC"))
        end_of_day = start_of_day + timedelta(days=1)

        result = await self.db.execute(
            select(Meal)
            .where(
                Meal.user_id == self.user_id,
                Meal.logged_at >= start_of_day,
                Meal.logged_at < end_of_day,
            )
            .options(selectinload(Meal.ingredients).selectinload(MealIngredient.food_item))
            .order_by(Meal.logged_at)
        )
        return list(result.scalars().all())

    async def update_meal(self, meal_id: int, meal_data: MealUpdate) -> Meal | None:
        """Update a meal's name and notes."""
        meal = await self.get_meal(meal_id)
        if not meal:
            return None

        if meal_data.name is not None:
            meal.name = meal_data.name
        if meal_data.notes is not None:
            meal.notes = meal_data.notes

        await self.db.flush()
        await self.db.refresh(meal)
        return meal

    async def delete_meal(self, meal_id: int) -> bool:
        """Delete a meal and its ingredients."""
        meal = await self.get_meal(meal_id)
        if not meal:
            return False

        await self.db.delete(meal)
        return True

    async def add_ingredient(
        self, meal_id: int, ingredient_data: MealIngredientCreate, food_item: FoodItem
    ) -> MealIngredient | None:
        """Add an ingredient to a meal, calculating and storing nutrition at log time."""
        meal = await self.get_meal(meal_id)
        if not meal:
            return None

        # Calculate nutrition based on amount
        amount_g = ingredient_data.amount_g
        nutrition = self._calculate_nutrition(food_item, amount_g)

        ingredient = MealIngredient(
            meal_id=meal_id,
            food_item_id=ingredient_data.food_item_id,
            amount_g=amount_g,
            **nutrition,
        )

        self.db.add(ingredient)
        await self.db.flush()
        await self.db.refresh(ingredient)
        return ingredient

    async def remove_ingredient(self, meal_id: int, ingredient_id: int) -> bool:
        """Remove an ingredient from a meal."""
        result = await self.db.execute(
            select(MealIngredient).where(
                MealIngredient.id == ingredient_id,
                MealIngredient.meal_id == meal_id,
            )
        )
        ingredient = result.scalar_one_or_none()
        if not ingredient:
            return False

        await self.db.delete(ingredient)
        return True

    def _calculate_nutrition(self, food_item: FoodItem, amount_g: Decimal) -> dict:
        """Calculate nutrition values for a given amount of food.

        Nutrition is stored at log time to keep historical data accurate.
        """
        multiplier = amount_g / Decimal("100")

        def calc(per_100g: Decimal | None) -> Decimal | None:
            if per_100g is None:
                return None
            return (per_100g * multiplier).quantize(Decimal("0.01"))

        return {
            "calories": calc(food_item.calories_per_100g),
            "protein_g": calc(food_item.protein_per_100g),
            "carbs_g": calc(food_item.carbs_per_100g),
            "fat_g": calc(food_item.fat_per_100g),
            "fiber_g": calc(food_item.fiber_per_100g),
            "sodium_mg": calc(food_item.sodium_mg),
            "potassium_mg": calc(food_item.potassium_mg),
            "vitamin_c_mg": calc(food_item.vitamin_c_mg),
            "vitamin_d_ug": calc(food_item.vitamin_d_ug),
            "iron_mg": calc(food_item.iron_mg),
            "calcium_mg": calc(food_item.calcium_mg),
            "magnesium_mg": calc(food_item.magnesium_mg),
            "vitamin_b12_ug": calc(food_item.vitamin_b12_ug),
            "folate_ug": calc(food_item.folate_ug),
        }
