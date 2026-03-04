from datetime import date
from decimal import Decimal

from pydantic import BaseModel


class DailyNutritionSummary(BaseModel):
    """Aggregated nutrition for a single day."""
    date: date
    total_calories: Decimal
    total_protein_g: Decimal
    total_carbs_g: Decimal
    total_fat_g: Decimal
    total_fiber_g: Decimal
    total_sodium_mg: Decimal
    total_vitamin_c_mg: Decimal
    total_vitamin_d_ug: Decimal
    total_iron_mg: Decimal
    total_calcium_mg: Decimal
    total_magnesium_mg: Decimal
    total_vitamin_b12_ug: Decimal
    total_folate_ug: Decimal
    meal_count: int


class NutritionRangeSummary(BaseModel):
    """Aggregated nutrition over a date range."""
    start_date: date
    end_date: date
    days: int
    avg_calories: Decimal
    avg_protein_g: Decimal
    avg_carbs_g: Decimal
    avg_fat_g: Decimal
    avg_fiber_g: Decimal
    avg_sodium_mg: Decimal
    avg_vitamin_c_mg: Decimal
    avg_vitamin_d_ug: Decimal
    avg_iron_mg: Decimal
    avg_calcium_mg: Decimal
    avg_magnesium_mg: Decimal
    avg_vitamin_b12_ug: Decimal
    avg_folate_ug: Decimal
    total_meals: int
