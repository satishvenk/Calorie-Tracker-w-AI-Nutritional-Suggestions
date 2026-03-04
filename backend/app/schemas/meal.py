from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class IngredientNutrition(BaseModel):
    """Calculated nutrition values for a meal ingredient."""
    calories: Decimal | None = None
    protein_g: Decimal | None = None
    carbs_g: Decimal | None = None
    fat_g: Decimal | None = None
    fiber_g: Decimal | None = None
    sodium_mg: Decimal | None = None
    vitamin_c_mg: Decimal | None = None
    vitamin_d_ug: Decimal | None = None
    iron_mg: Decimal | None = None
    calcium_mg: Decimal | None = None
    magnesium_mg: Decimal | None = None
    vitamin_b12_ug: Decimal | None = None
    folate_ug: Decimal | None = None


class MealIngredientCreate(BaseModel):
    food_item_id: int
    amount_g: Decimal


class MealIngredientResponse(IngredientNutrition):
    model_config = ConfigDict(from_attributes=True)

    id: int
    meal_id: int
    food_item_id: int
    amount_g: Decimal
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
    total_calories: Decimal | None = None
    total_protein_g: Decimal | None = None
    total_carbs_g: Decimal | None = None
    total_fat_g: Decimal | None = None
