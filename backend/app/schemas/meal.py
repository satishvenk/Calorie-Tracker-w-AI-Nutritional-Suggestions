from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class IngredientNutrition(BaseModel):
    """Calculated nutrition values for a meal ingredient."""
    calories: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    fiber_g: float | None = None
    sodium_mg: float | None = None
    potassium_mg: float | None = None
    vitamin_c_mg: float | None = None
    vitamin_d_ug: float | None = None
    iron_mg: float | None = None
    calcium_mg: float | None = None
    magnesium_mg: float | None = None
    vitamin_b12_ug: float | None = None
    folate_ug: float | None = None


class MealIngredientCreate(BaseModel):
    food_item_id: int
    amount_g: Decimal


class MealIngredientResponse(IngredientNutrition):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meal_id: int
    food_item_id: int
    amount_g: float
    food_name: str | None = None


class MealCreate(BaseModel):
    name: str | None = None
    notes: str | None = None
    logged_at: datetime | None = None


class MealUpdate(BaseModel):
    name: str | None = None
    notes: str | None = None


class MealResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    name: str | None
    logged_at: datetime
    notes: str | None
    ingredients: list[MealIngredientResponse] = []


class MealSummary(BaseModel):
    """Summary of a meal without full ingredient details."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str | None
    logged_at: datetime
    total_calories: float | None = None
    total_protein_g: float | None = None
    total_carbs_g: float | None = None
    total_fat_g: float | None = None
