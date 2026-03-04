from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class FoodItemBase(BaseModel):
    name: str
    brand: str | None = None
    barcode: str | None = None
    serving_size_g: Decimal | None = None
    calories_per_100g: Decimal | None = None
    protein_per_100g: Decimal | None = None
    carbs_per_100g: Decimal | None = None
    fat_per_100g: Decimal | None = None
    fiber_per_100g: Decimal | None = None
    sugar_per_100g: Decimal | None = None
    sodium_mg: Decimal | None = None
    potassium_mg: Decimal | None = None
    calcium_mg: Decimal | None = None
    iron_mg: Decimal | None = None
    magnesium_mg: Decimal | None = None
    zinc_mg: Decimal | None = None
    vitamin_c_mg: Decimal | None = None
    vitamin_d_ug: Decimal | None = None
    vitamin_b12_ug: Decimal | None = None
    folate_ug: Decimal | None = None


class FoodItemCreate(FoodItemBase):
    external_id: str | None = None
    source: str | None = None


class FoodItemResponse(FoodItemBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    external_id: str | None = None
    source: str | None = None


class FoodSearchResult(BaseModel):
    """Represents a food item from external search (USDA)."""
    external_id: str
    source: str
    name: str
    brand: str | None = None
    calories_per_100g: Decimal | None = None
    protein_per_100g: Decimal | None = None
    carbs_per_100g: Decimal | None = None
    fat_per_100g: Decimal | None = None


class FoodSearchResponse(BaseModel):
    results: list[FoodSearchResult]
    total: int
