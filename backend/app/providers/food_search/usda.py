from decimal import Decimal

import httpx

from app.config import settings
from app.providers.food_search.base import FoodSearchProvider
from app.schemas.food import FoodItemCreate, FoodPortionBase, FoodSearchResult


# USDA nutrient IDs for the nutrients we track
NUTRIENT_IDS = {
    "energy": 1008,          # kcal
    "protein": 1003,         # g
    "carbs": 1005,           # g (carbohydrate, by difference)
    "fat": 1004,             # g (total lipid)
    "fiber": 1079,           # g (total dietary fiber)
    "sugar": 2000,           # g (total sugars)
    "sodium": 1093,          # mg
    "potassium": 1092,       # mg
    "calcium": 1087,         # mg
    "iron": 1089,            # mg
    "magnesium": 1090,       # mg
    "zinc": 1095,            # mg
    "vitamin_c": 1162,       # mg (ascorbic acid)
    "vitamin_d": 1114,       # ug (D2 + D3)
    "vitamin_b12": 1178,     # ug
    "folate": 1177,          # ug (total)
}


class USDAProvider(FoodSearchProvider):
    """USDA FoodData Central API provider."""

    BASE_URL = "https://api.nal.usda.gov/fdc/v1"
    source = "usda"

    def __init__(self):
        self.api_key = settings.usda_api_key

    async def search(self, query: str, page_size: int = 25) -> list[FoodSearchResult]:
        """Search USDA database for food items."""
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{self.BASE_URL}/foods/search",
                params={"api_key": self.api_key},
                json={
                    "query": query,
                    "pageSize": page_size,
                    "dataType": ["Foundation", "SR Legacy"],  # Prefer whole foods
                },
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()

        results = []
        for food in data.get("foods", []):
            nutrients = {n["nutrientId"]: n.get("value") for n in food.get("foodNutrients", [])}

            results.append(
                FoodSearchResult(
                    external_id=str(food["fdcId"]),
                    source="usda",
                    name=food.get("description", "Unknown"),
                    brand=food.get("brandOwner"),
                    calories_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["energy"])),
                    protein_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["protein"])),
                    carbs_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["carbs"])),
                    fat_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["fat"])),
                )
            )

        return results

    async def get_food_details(self, external_id: str) -> FoodItemCreate | None:
        """Get detailed nutrition data for a USDA food item."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/food/{external_id}",
                params={"api_key": self.api_key},
                timeout=30.0,
            )
            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()

        # Build nutrient lookup from response
        nutrients = {}
        for nutrient in data.get("foodNutrients", []):
            nutrient_id = nutrient.get("nutrient", {}).get("id")
            if nutrient_id:
                nutrients[nutrient_id] = nutrient.get("amount")

        portions = self._parse_portions(data.get("foodPortions", []))

        return FoodItemCreate(
            portions=portions,
            external_id=str(data["fdcId"]),
            source="usda",
            name=data.get("description", "Unknown"),
            brand=data.get("brandOwner"),
            serving_size_g=self._to_decimal(data.get("servingSize")),
            calories_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["energy"])),
            protein_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["protein"])),
            carbs_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["carbs"])),
            fat_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["fat"])),
            fiber_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["fiber"])),
            sugar_per_100g=self._to_decimal(nutrients.get(NUTRIENT_IDS["sugar"])),
            sodium_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["sodium"])),
            potassium_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["potassium"])),
            calcium_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["calcium"])),
            iron_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["iron"])),
            magnesium_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["magnesium"])),
            zinc_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["zinc"])),
            vitamin_c_mg=self._to_decimal(nutrients.get(NUTRIENT_IDS["vitamin_c"])),
            vitamin_d_ug=self._to_decimal(nutrients.get(NUTRIENT_IDS["vitamin_d"])),
            vitamin_b12_ug=self._to_decimal(nutrients.get(NUTRIENT_IDS["vitamin_b12"])),
            folate_ug=self._to_decimal(nutrients.get(NUTRIENT_IDS["folate"])),
        )

    @staticmethod
    def _to_decimal(value: float | int | None) -> Decimal | None:
        """Convert a numeric value to Decimal, handling None."""
        if value is None:
            return None
        return Decimal(str(value))

    @staticmethod
    def _parse_portions(raw_portions: list[dict]) -> list[FoodPortionBase]:
        """Convert USDA foodPortions array into our FoodPortionBase list.

        USDA shape varies between Foundation and SR Legacy entries. We try
        portionDescription first (preformatted), then synthesize from
        amount + measureUnit.name + modifier. Portions without a usable
        gramWeight are skipped — without grams the row is meaningless to us.
        """
        out: list[FoodPortionBase] = []
        for idx, p in enumerate(raw_portions):
            gram_weight = p.get("gramWeight")
            if gram_weight is None:
                continue

            label = p.get("portionDescription")
            if not label:
                amount = p.get("amount")
                unit = (p.get("measureUnit") or {}).get("name") or ""
                modifier = p.get("modifier") or ""
                # Skip useless "undetermined" measure units USDA emits.
                if unit.lower() == "undetermined":
                    unit = ""
                parts = [str(amount) if amount is not None else "", unit, modifier]
                label = " ".join(part for part in parts if part).strip()

            if not label:
                continue

            out.append(
                FoodPortionBase(
                    label=label,
                    gram_weight=float(gram_weight),
                    sort_order=idx,
                )
            )
        return out
