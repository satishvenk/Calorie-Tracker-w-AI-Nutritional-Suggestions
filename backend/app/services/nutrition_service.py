from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import DailyLogEntry, DailyLogIngredient
from app.schemas.nutrition import DailyNutritionSummary, NutritionRangeSummary


# Columns we sum across both daily and range queries. Keeping this in one
# place avoids drift between the two query bodies.
_NUTRIENT_COLUMNS = [
    ("calories", DailyLogIngredient.calories),
    ("protein", DailyLogIngredient.protein_g),
    ("carbs", DailyLogIngredient.carbs_g),
    ("fat", DailyLogIngredient.fat_g),
    ("fiber", DailyLogIngredient.fiber_g),
    ("sodium", DailyLogIngredient.sodium_mg),
    ("potassium", DailyLogIngredient.potassium_mg),
    ("vitamin_c", DailyLogIngredient.vitamin_c_mg),
    ("vitamin_d", DailyLogIngredient.vitamin_d_ug),
    ("iron", DailyLogIngredient.iron_mg),
    ("calcium", DailyLogIngredient.calcium_mg),
    ("magnesium", DailyLogIngredient.magnesium_mg),
    ("vitamin_b12", DailyLogIngredient.vitamin_b12_ug),
    ("folate", DailyLogIngredient.folate_ug),
]


def _sum_columns():
    return [
        func.coalesce(func.sum(col), 0).label(name) for name, col in _NUTRIENT_COLUMNS
    ]


class NutritionService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def get_daily_summary(self, target_date: date) -> DailyNutritionSummary:
        """Aggregate all logged nutrition for a single day."""
        result = await self.db.execute(
            select(
                *_sum_columns(),
                func.count(func.distinct(DailyLogEntry.id)).label("meal_count"),
            )
            .select_from(DailyLogIngredient)
            .join(DailyLogEntry, DailyLogIngredient.log_entry_id == DailyLogEntry.id)
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date == target_date,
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
        """Average nutrition across days in [start_date, end_date]."""
        # Days that actually had any logged ingredient — divisor for the average.
        days_query = await self.db.execute(
            select(func.count(func.distinct(DailyLogEntry.date))).where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date >= start_date,
                DailyLogEntry.date <= end_date,
            )
        )
        days_with_logs = days_query.scalar() or 1  # avoid division by zero

        result = await self.db.execute(
            select(
                *_sum_columns(),
                func.count(func.distinct(DailyLogEntry.id)).label("meal_count"),
            )
            .select_from(DailyLogIngredient)
            .join(DailyLogEntry, DailyLogIngredient.log_entry_id == DailyLogEntry.id)
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date >= start_date,
                DailyLogEntry.date <= end_date,
            )
        )
        row = result.one()
        divisor = Decimal(str(days_with_logs))

        def avg(total) -> Decimal:
            return (Decimal(str(total)) / divisor).quantize(Decimal("0.01"))

        return NutritionRangeSummary(
            start_date=start_date,
            end_date=end_date,
            days=days_with_logs,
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
