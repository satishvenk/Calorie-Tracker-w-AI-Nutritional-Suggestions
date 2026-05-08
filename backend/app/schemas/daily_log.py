from datetime import date as date_type
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.meal_type import MealType
from app.schemas.saved_meal import IngredientNutritionSnapshot


class DailyLogIngredientCreate(BaseModel):
    """Add a single ingredient to a meal block on a given day."""
    food_item_id: int
    amount_g: float
    portion_label: str | None = None
    portion_quantity: float | None = None


class DailyLogIngredientResponse(IngredientNutritionSnapshot):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_item_id: int
    food_name: str | None = None
    amount_g: float
    portion_label: str | None = None
    portion_quantity: float | None = None


class MealBlockTotals(BaseModel):
    """Per-block aggregated totals for the day view."""
    calories: float
    protein_g: float
    carbs_g: float
    fat_g: float
    fiber_g: float


class MealBlock(BaseModel):
    """A single meal block (breakfast/lunch/dinner/snacks) for a given day.

    entry_id is null for empty blocks — the iOS day view always renders
    all four blocks regardless of whether the user has logged anything yet.
    """
    meal_type: MealType
    entry_id: int | None
    ingredients: list[DailyLogIngredientResponse] = []
    totals: MealBlockTotals


class DailyLogResponse(BaseModel):
    """Full day view: four meal blocks plus a daily totals roll-up.

    `completed` is true when the user has explicitly marked the day done
    (used by the rolling-average nutrient analysis to filter days).
    `completed_at` is the latest completion timestamp across the day's
    blocks; null when the day is not marked complete.
    """
    date: date_type
    blocks: list[MealBlock]
    totals: MealBlockTotals
    completed: bool = False
    completed_at: datetime | None = None


class AddIngredientsRequest(BaseModel):
    """Add one or more ingredients to a meal block in a single call."""
    ingredients: list[DailyLogIngredientCreate]
