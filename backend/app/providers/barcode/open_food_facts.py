from decimal import Decimal

import httpx

from app.providers.barcode.base import BarcodeProvider
from app.schemas.food import FoodItemCreate


class OpenFoodFactsProvider(BarcodeProvider):
    """Open Food Facts barcode lookup provider.

    No API key required. Free and open source.
    https://world.openfoodfacts.org/
    """

    BASE_URL = "https://world.openfoodfacts.org/api/v0/product"

    async def lookup(self, barcode: str) -> FoodItemCreate | None:
        """Look up a product by barcode via Open Food Facts."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{self.BASE_URL}/{barcode}.json",
                timeout=15.0,
                headers={"User-Agent": "CalorieTracker/1.0"},
            )
            response.raise_for_status()
            data = response.json()

        # status=1 means product found, status=0 means not found
        if data.get("status") != 1:
            return None

        product = data.get("product", {})
        nutriments = product.get("nutriments", {})

        return FoodItemCreate(
            external_id=barcode,
            source="open_food_facts",
            name=product.get("product_name") or product.get("product_name_en") or "Unknown",
            brand=product.get("brands"),
            barcode=barcode,
            serving_size_g=self._parse_serving_size(product.get("serving_size")),
            calories_per_100g=self._to_decimal(nutriments.get("energy-kcal_100g")),
            protein_per_100g=self._to_decimal(nutriments.get("proteins_100g")),
            carbs_per_100g=self._to_decimal(nutriments.get("carbohydrates_100g")),
            fat_per_100g=self._to_decimal(nutriments.get("fat_100g")),
            fiber_per_100g=self._to_decimal(nutriments.get("fiber_100g")),
            sugar_per_100g=self._to_decimal(nutriments.get("sugars_100g")),
            # OFF stores sodium in g/100g — convert to mg
            sodium_mg=self._grams_to_mg(nutriments.get("sodium_100g")),
            potassium_mg=self._grams_to_mg(nutriments.get("potassium_100g")),
            calcium_mg=self._grams_to_mg(nutriments.get("calcium_100g")),
            iron_mg=self._grams_to_mg(nutriments.get("iron_100g")),
            magnesium_mg=self._grams_to_mg(nutriments.get("magnesium_100g")),
            zinc_mg=self._grams_to_mg(nutriments.get("zinc_100g")),
            vitamin_c_mg=self._grams_to_mg(nutriments.get("vitamin-c_100g")),
            vitamin_d_ug=self._to_decimal(nutriments.get("vitamin-d_100g")),
            vitamin_b12_ug=self._to_decimal(nutriments.get("vitamin-b12_100g")),
            folate_ug=self._to_decimal(nutriments.get("folate_100g")),
        )

    @staticmethod
    def _to_decimal(value: float | int | str | None) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(str(value))
        except Exception:
            return None

    @staticmethod
    def _grams_to_mg(value: float | int | str | None) -> Decimal | None:
        """Convert g/100g to mg/100g (multiply by 1000)."""
        if value is None:
            return None
        try:
            return (Decimal(str(value)) * 1000).quantize(Decimal("0.01"))
        except Exception:
            return None

    @staticmethod
    def _parse_serving_size(value: str | None) -> Decimal | None:
        """Extract numeric grams from serving size string (e.g. '30g' → 30)."""
        if not value:
            return None
        import re
        match = re.search(r"([\d.]+)\s*g", value, re.IGNORECASE)
        if match:
            try:
                return Decimal(match.group(1))
            except Exception:
                return None
        return None
