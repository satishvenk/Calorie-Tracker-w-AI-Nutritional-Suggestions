from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class FoodPortionBase(BaseModel):
    """A user-selectable portion option for a food (e.g. '1 medium banana')."""
    label: str
    gram_weight: float
    sort_order: int = 0


class FoodPortionResponse(FoodPortionBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class FoodItemBase(BaseModel):
    name: str
    brand: str | None = None
    barcode: str | None = None
    serving_size_g: float | None = None
    calories_per_100g: float | None = None
    protein_per_100g: float | None = None
    carbs_per_100g: float | None = None
    fat_per_100g: float | None = None
    fiber_per_100g: float | None = None
    sugar_per_100g: float | None = None
    sodium_mg: float | None = None
    potassium_mg: float | None = None
    calcium_mg: float | None = None
    iron_mg: float | None = None
    magnesium_mg: float | None = None
    zinc_mg: float | None = None
    vitamin_c_mg: float | None = None
    vitamin_d_ug: float | None = None
    vitamin_b12_ug: float | None = None
    folate_ug: float | None = None


class FoodItemCreate(FoodItemBase):
    external_id: str | None = None
    source: str | None = None
    # Portions returned by the provider, persisted alongside the food item.
    portions: list[FoodPortionBase] = []


class FoodItemResponse(FoodItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str | None = None
    source: str | None = None
    portions: list[FoodPortionResponse] = []


class FoodSearchResult(BaseModel):
    """Represents a food item from external search (USDA)."""
    external_id: str
    source: str
    name: str
    brand: str | None = None
    calories_per_100g: float | None = None
    protein_per_100g: float | None = None
    carbs_per_100g: float | None = None
    fat_per_100g: float | None = None


class FoodSearchResponse(BaseModel):
    results: list[FoodSearchResult]
    total: int
