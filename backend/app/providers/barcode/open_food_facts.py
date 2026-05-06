import re
from decimal import Decimal

import httpx

from app.providers.barcode.base import BarcodeProvider
from app.schemas.food import FoodItemCreate, FoodPortionBase


class OpenFoodFactsProvider(BarcodeProvider):
    """Open Food Facts barcode lookup provider.

    No API key required. Free and open source.
    https://world.openfoodfacts.org/
    """

    BASE_URL = "https://world.openfoodfacts.org/api/v0/product"

    # Nutriment keys we read from OFF, mapped to our FoodItemCreate field names.
    _NUTRIENT_MAP = {
        "energy-kcal": "calories_per_100g",
        "proteins": "protein_per_100g",
        "carbohydrates": "carbs_per_100g",
        "fat": "fat_per_100g",
        "fiber": "fiber_per_100g",
        "sugars": "sugar_per_100g",
    }

    # These are stored in g/100g by OFF — we convert to mg.
    _MG_NUTRIENT_MAP = {
        "sodium": "sodium_mg",
        "potassium": "potassium_mg",
        "calcium": "calcium_mg",
        "iron": "iron_mg",
        "magnesium": "magnesium_mg",
        "zinc": "zinc_mg",
        "vitamin-c": "vitamin_c_mg",
    }

    # These are stored in µg or small units — no mg conversion.
    _UG_NUTRIENT_MAP = {
        "vitamin-d": "vitamin_d_ug",
        "vitamin-b12": "vitamin_b12_ug",
        "folate": "folate_ug",
    }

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

        if data.get("status") != 1:
            return None

        product = data.get("product", {})
        nutriments = product.get("nutriments", {})

        # --- Portions ---
        portions = self._build_portions(product)

        # --- Nutrition (per 100g) ---
        nutrition = {}
        for off_key, field in self._NUTRIENT_MAP.items():
            nutrition[field] = self._to_decimal(nutriments.get(f"{off_key}_100g"))

        for off_key, field in self._MG_NUTRIENT_MAP.items():
            raw = self._to_decimal(nutriments.get(f"{off_key}_100g"))
            nutrition[field] = (
                (raw * 1000).quantize(Decimal("0.01"))
                if raw is not None
                else None
            )

        for off_key, field in self._UG_NUTRIENT_MAP.items():
            nutrition[field] = self._to_decimal(nutriments.get(f"{off_key}_100g"))

        serving_g = (
            float(self._parse_serving_size(product.get("serving_size")) or 0)
            or None
        )

        return FoodItemCreate(
            portions=portions,
            external_id=barcode,
            source="open_food_facts",
            name=(
                product.get("product_name")
                or product.get("product_name_en")
                or "Unknown"
            ),
            brand=product.get("brands"),
            barcode=barcode,
            serving_size_g=serving_g,
            **nutrition,
        )

    # --- Portion building ---

    @classmethod
    def _build_portions(cls, product: dict) -> list[FoodPortionBase]:
        """Build portion options from OFF product data.

        Prefers serving_quantity (numeric grams) over regex-parsing
        serving_size. Also adds a whole-package option from product_quantity
        if it differs from serving size.
        """
        portions: list[FoodPortionBase] = []
        serving_qty = cls._to_decimal(product.get("serving_quantity"))
        serving_size_str = product.get("serving_size")

        # Primary portion: one serving
        if serving_qty and serving_qty > 0:
            label = serving_size_str or f"1 serving ({serving_qty}g)"
            portions.append(
                FoodPortionBase(
                    label=str(label),
                    gram_weight=float(serving_qty),
                    sort_order=0,
                )
            )
        elif serving_size_str:
            # Fallback: parse grams from "30g" style strings
            parsed = cls._parse_serving_size(serving_size_str)
            if parsed:
                portions.append(
                    FoodPortionBase(
                        label=serving_size_str,
                        gram_weight=float(parsed),
                        sort_order=0,
                    )
                )

        # Whole package portion (if meaningfully different from serving)
        pkg_qty = cls._to_decimal(product.get("product_quantity"))
        serving_g = serving_qty or Decimal("0")
        is_different = pkg_qty and pkg_qty > 0 and abs(pkg_qty - serving_g) > 1
        if is_different:
            quantity_str = product.get("quantity") or f"{pkg_qty}g"
            portions.append(
                FoodPortionBase(
                    label=f"1 package ({quantity_str})",
                    gram_weight=float(pkg_qty),
                    sort_order=1,
                )
            )

        return portions

    # --- Helpers ---

    @staticmethod
    def _to_decimal(value: float | int | str | None) -> Decimal | None:
        if value is None:
            return None
        try:
            return Decimal(str(value))
        except Exception:
            return None

    @staticmethod
    def _parse_serving_size(value: str | None) -> Decimal | None:
        """Extract numeric grams from serving size string (e.g. '30g' -> 30)."""
        if not value:
            return None
        match = re.search(r"([\d.]+)\s*g\b", value, re.IGNORECASE)
        if match:
            try:
                return Decimal(match.group(1))
            except Exception:
                return None
        return None
