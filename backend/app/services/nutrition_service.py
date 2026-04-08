from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import and_, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import Meal, MealIngredient
from app.schemas.nutrition import DailyNutritionSummary, NutritionRangeSummary


class NutritionService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def get_daily_summary(self, target_date: date) -> DailyNutritionSummary:
        """Get aggregated nutrition for a single day."""
        start_of_day = datetime.combine(target_date, datetime.min.time(), tzinfo=ZoneInfo("UTC"))
        end_of_day = start_of_day + timedelta(days=1)

        # Query to aggregate all nutrients for the day
        result = await self.db.execute(
            select(
                func.coalesce(func.sum(MealIngredient.calories), 0).label("calories"),
                func.coalesce(func.sum(MealIngredient.protein_g), 0).label("protein"),
                func.coalesce(func.sum(MealIngredient.carbs_g), 0).label("carbs"),
                func.coalesce(func.sum(MealIngredient.fat_g), 0).label("fat"),
                func.coalesce(func.sum(MealIngredient.fiber_g), 0).label("fiber"),
                func.coalesce(func.sum(MealIngredient.sodium_mg), 0).label("sodium"),
                func.coalesce(func.sum(MealIngredient.potassium_mg), 0).label("potassium"),
                func.coalesce(func.sum(MealIngredient.vitamin_c_mg), 0).label("vitamin_c"),
                func.coalesce(func.sum(MealIngredient.vitamin_d_ug), 0).label("vitamin_d"),
                func.coalesce(func.sum(MealIngredient.iron_mg), 0).label("iron"),
                func.coalesce(func.sum(MealIngredient.calcium_mg), 0).label("calcium"),
                func.coalesce(func.sum(MealIngredient.magnesium_mg), 0).label("magnesium"),
                func.coalesce(func.sum(MealIngredient.vitamin_b12_ug), 0).label("vitamin_b12"),
                func.coalesce(func.sum(MealIngredient.folate_ug), 0).label("folate"),
                func.count(func.distinct(Meal.id)).label("meal_count"),
            )
            .select_from(MealIngredient)
            .join(Meal, MealIngredient.meal_id == Meal.id)
            .where(
                Meal.user_id == self.user_id,
                Meal.logged_at >= start_of_day,
                Meal.logged_at < end_of_day,
            )
        )

        row = result.one()

        return DailyNutritionSummary(
            date=target_date,
            total_calories=Decimal(str(row.calories)),
            total_protein_g=Decimal(str(row.protein)),
            total_carbs_g=Decimal(str(row.carbs)),
            total_fat_g=Decimal(str(row.fat)),
            total_fiber_g=Decimal(str(row.fiber)),
            total_sodium_mg=Decimal(str(row.sodium)),
            total_potassium_mg=Decimal(str(row.potassium)),
            total_vitamin_c_mg=Decimal(str(row.vitamin_c)),
            total_vitamin_d_ug=Decimal(str(row.vitamin_d)),
            total_iron_mg=Decimal(str(row.iron)),
            total_calcium_mg=Decimal(str(row.calcium)),
            total_magnesium_mg=Decimal(str(row.magnesium)),
            total_vitamin_b12_ug=Decimal(str(row.vitamin_b12)),
            total_folate_ug=Decimal(str(row.folate)),
            meal_count=row.meal_count,
        )

    async def get_range_summary(
        self, start_date: date, end_date: date
    ) -> NutritionRangeSummary:
        """Get averaged nutrition over a date range."""
        start_dt = datetime.combine(start_date, datetime.min.time(), tzinfo=ZoneInfo("UTC"))
        end_dt = datetime.combine(end_date, datetime.min.time(), tzinfo=ZoneInfo("UTC")) + timedelta(days=1)

        # Count distinct days with meals
        days_query = await self.db.execute(
            select(func.count(func.distinct(func.date(Meal.logged_at))))
            .where(
                Meal.user_id == self.user_id,
                Meal.logged_at >= start_dt,
                Meal.logged_at < end_dt,
            )
        )
        days_with_meals = days_query.scalar() or 1  # Avoid division by zero

        # Query totals
        result = await self.db.execute(
            select(
                func.coalesce(func.sum(MealIngredient.calories), 0).label("calories"),
                func.coalesce(func.sum(MealIngredient.protein_g), 0).label("protein"),
                func.coalesce(func.sum(MealIngredient.carbs_g), 0).label("carbs"),
                func.coalesce(func.sum(MealIngredient.fat_g), 0).label("fat"),
                func.coalesce(func.sum(MealIngredient.fiber_g), 0).label("fiber"),
                func.coalesce(func.sum(MealIngredient.sodium_mg), 0).label("sodium"),
                func.coalesce(func.sum(MealIngredient.potassium_mg), 0).label("potassium"),
                func.coalesce(func.sum(MealIngredient.vitamin_c_mg), 0).label("vitamin_c"),
                func.coalesce(func.sum(MealIngredient.vitamin_d_ug), 0).label("vitamin_d"),
                func.coalesce(func.sum(MealIngredient.iron_mg), 0).label("iron"),
                func.coalesce(func.sum(MealIngredient.calcium_mg), 0).label("calcium"),
                func.coalesce(func.sum(MealIngredient.magnesium_mg), 0).label("magnesium"),
                func.coalesce(func.sum(MealIngredient.vitamin_b12_ug), 0).label("vitamin_b12"),
                func.coalesce(func.sum(MealIngredient.folate_ug), 0).label("folate"),
                func.count(func.distinct(Meal.id)).label("meal_count"),
            )
            .select_from(MealIngredient)
            .join(Meal, MealIngredient.meal_id == Meal.id)
            .where(
                Meal.user_id == self.user_id,
                Meal.logged_at >= start_dt,
                Meal.logged_at < end_dt,
            )
        )

        row = result.one()
        divisor = Decimal(str(days_with_meals))

        def avg(total: float) -> Decimal:
            return (Decimal(str(total)) / divisor).quantize(Decimal("0.01"))

        return NutritionRangeSummary(
            start_date=start_date,
            end_date=end_date,
            days=days_with_meals,
            avg_calories=avg(row.calories),
            avg_protein_g=avg(row.protein),
            avg_carbs_g=avg(row.carbs),
            avg_fat_g=avg(row.fat),
            avg_fiber_g=avg(row.fiber),
            avg_sodium_mg=avg(row.sodium),
            avg_potassium_mg=avg(row.potassium),
            avg_vitamin_c_mg=avg(row.vitamin_c),
            avg_vitamin_d_ug=avg(row.vitamin_d),
            avg_iron_mg=avg(row.iron),
            avg_calcium_mg=avg(row.calcium),
            avg_magnesium_mg=avg(row.magnesium),
            avg_vitamin_b12_ug=avg(row.vitamin_b12),
            avg_folate_ug=avg(row.folate),
            total_meals=row.meal_count,
        )
