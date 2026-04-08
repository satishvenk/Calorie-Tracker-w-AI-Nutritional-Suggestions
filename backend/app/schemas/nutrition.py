from datetime import date

from pydantic import BaseModel


class DailyNutritionSummary(BaseModel):
    """Aggregated nutrition for a single day."""
    date: date
    total_calories: float
    total_protein_g: float
    total_carbs_g: float
    total_fat_g: float
    total_fiber_g: float
    total_sodium_mg: float
    total_potassium_mg: float
    total_vitamin_c_mg: float
    total_vitamin_d_ug: float
    total_iron_mg: float
    total_calcium_mg: float
    total_magnesium_mg: float
    total_vitamin_b12_ug: float
    total_folate_ug: float
    meal_count: int


class NutritionRangeSummary(BaseModel):
    """Aggregated nutrition over a date range."""
    start_date: date
    end_date: date
    days: int
    avg_calories: float
    avg_protein_g: float
    avg_carbs_g: float
    avg_fat_g: float
    avg_fiber_g: float
    avg_sodium_mg: float
    avg_potassium_mg: float
    avg_vitamin_c_mg: float
    avg_vitamin_d_ug: float
    avg_iron_mg: float
    avg_calcium_mg: float
    avg_magnesium_mg: float
    avg_vitamin_b12_ug: float
    avg_folate_ug: float
    total_meals: int
