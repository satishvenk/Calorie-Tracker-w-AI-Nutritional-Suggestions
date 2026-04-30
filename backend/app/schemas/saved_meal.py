from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IngredientNutritionSnapshot(BaseModel):
    """Nutrition values stored at log/template-add time. All optional —
    USDA does not always have every micronutrient for every food."""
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


class SavedMealIngredientCreate(BaseModel):
    """Client request to add an ingredient to a saved meal template.

    Client picks a portion from the food's portions list and sends the
    label + quantity for display, plus the computed amount_g for math.
    Or omits the portion fields and sends amount_g directly.
    """
    food_item_id: int
    amount_g: float
    portion_label: str | None = None
    portion_quantity: float | None = None


class SavedMealIngredientResponse(IngredientNutritionSnapshot):
    model_config = ConfigDict(from_attributes=True)
    id: int
    food_item_id: int
    food_name: str | None = None
    amount_g: float
    portion_label: str | None = None
    portion_quantity: float | None = None


class SavedMealCreate(BaseModel):
    name: str
    description: str | None = None
    ingredients: list[SavedMealIngredientCreate] = []


class SavedMealUpdate(BaseModel):
    """All fields optional — partial updates supported."""
    name: str | None = None
    description: str | None = None
    # If provided, replaces the existing ingredients list wholesale.
    ingredients: list[SavedMealIngredientCreate] | None = None


class SavedMealResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    created_at: datetime
    ingredients: list[SavedMealIngredientResponse] = []
