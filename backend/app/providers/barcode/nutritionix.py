from decimal import Decimal

import httpx

from app.config import settings
from app.providers.barcode.base import BarcodeProvider
from app.schemas.food import FoodItemCreate, FoodPortionBase


class NutritionixProvider(BarcodeProvider):
    """Nutritionix barcode lookup provider.

    Uses /v2/search/item?upc=... to fetch a single product by UPC.
    Requires NUTRITIONIX_APP_ID and NUTRITIONIX_API_KEY in the environment.
    https://developer.nutritionix.com/
    """

    BASE_URL = "https://trackapi.nutritionix.com/v2/search/item"

    # nf_* fields are reported per serving. We divide by serving_weight_grams
    # and scale to per 100g to match the FoodItem storage convention. Each
    # tuple maps Nutritionix field → FoodItemCreate field.
    _MACRO_FIELDS = (
        ("nf_calories", "calories_per_100g"),
        ("nf_protein", "protein_per_100g"),
        ("nf_total_carbohydrate", "carbs_per_100g"),
        ("nf_total_fat", "fat_per_100g"),
        ("nf_dietary_fiber", "fiber_per_100g"),
        ("nf_sugars", "sugar_per_100g"),
        ("nf_sodium", "sodium_mg"),
        ("nf_potassium", "potassium_mg"),
    )

    # Micronutrients live in full_nutrients[]. Keys are USDA standard
    # attribute IDs (same IDs Nutritionix exposes). Values reported per
    # serving and converted to per 100g downstream.
    _FULL_NUTRIENT_FIELDS = (
        (301, "calcium_mg"),
        (303, "iron_mg"),
        (304, "magnesium_mg"),
        (309, "zinc_mg"),
        (401, "vitamin_c_mg"),
        (418, "vitamin_b12_ug"),
        (435, "folate_ug"),  # 435 = DFE; matches NIH ODS convention
    )

    # Vitamin D needs special handling — attr_id 328 is µg direct (preferred);
    # 324 is IU and requires conversion (1 µg = 40 IU).
    _VITAMIN_D_UG_ATTR = 328
    _VITAMIN_D_IU_ATTR = 324

    async def lookup(self, barcode: str) -> FoodItemCreate | None:
        """Look up a product by barcode via Nutritionix."""
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.BASE_URL,
                params={"upc": barcode},
                headers={
                    "x-app-id": settings.nutritionix_app_id,
                    "x-app-key": settings.nutritionix_api_key,
                    "User-Agent": "CalorieTracker/1.0",
                },
                timeout=15.0,
            )

        # Nutritionix returns 404 when the UPC is not in their DB.
        if response.status_code == 404:
            return None
        response.raise_for_status()

        data = response.json()
        foods = data.get("foods") or []
        if not foods:
            return None
        item = foods[0]

        serving_g = self._to_decimal(item.get("serving_weight_grams"))

        # Build a flat {attr_id: value} dict for full_nutrients lookups.
        full_nutrients = {
            n["attr_id"]: self._to_decimal(n.get("value"))
            for n in item.get("full_nutrients") or []
            if "attr_id" in n
        }

        nutrition = self._build_nutrition(item, full_nutrients, serving_g)
        portions = self._build_portions(item, serving_g)

        return FoodItemCreate(
            portions=portions,
            external_id=barcode,
            source="nutritionix",
            name=item.get("food_name") or "Unknown",
            brand=item.get("brand_name"),
            barcode=barcode,
            serving_size_g=float(serving_g) if serving_g else None,
            **nutrition,
        )

    # --- Nutrition extraction ---

    @classmethod
    def _build_nutrition(
        cls,
        item: dict,
        full_nutrients: dict[int, Decimal | None],
        serving_g: Decimal | None,
    ) -> dict[str, float | None]:
        """Convert per-serving values to per-100g for every nutrient field
        in the FoodItemCreate schema."""
        nutrition: dict[str, float | None] = {}

        for nx_field, fi_field in cls._MACRO_FIELDS:
            per_serving = cls._to_decimal(item.get(nx_field))
            nutrition[fi_field] = cls._per_100g(per_serving, serving_g)

        for attr_id, fi_field in cls._FULL_NUTRIENT_FIELDS:
            per_serving = full_nutrients.get(attr_id)
            nutrition[fi_field] = cls._per_100g(per_serving, serving_g)

        # Vitamin D — prefer µg direct, fall back to IU / 40.
        vit_d_ug = full_nutrients.get(cls._VITAMIN_D_UG_ATTR)
        if vit_d_ug is None:
            vit_d_iu = full_nutrients.get(cls._VITAMIN_D_IU_ATTR)
            if vit_d_iu is not None:
                vit_d_ug = vit_d_iu / Decimal("40")
        nutrition["vitamin_d_ug"] = cls._per_100g(vit_d_ug, serving_g)

        return nutrition

    @staticmethod
    def _per_100g(per_serving: Decimal | None, serving_g: Decimal | None) -> float | None:
        """Scale a per-serving value to per 100g. Returns None when either
        input is missing or serving_g is zero (no math possible)."""
        if per_serving is None or serving_g is None or serving_g == 0:
            return None
        scaled = (per_serving / serving_g * Decimal("100")).quantize(Decimal("0.01"))
        return float(scaled)

    # --- Portion building ---

    @classmethod
    def _build_portions(
        cls, item: dict, serving_g: Decimal | None
    ) -> list[FoodPortionBase]:
        """Build portion options from Nutritionix item data.

        Primary portion is the displayed serving (serving_qty + serving_unit).
        alt_measures contributes additional portion choices (cup, tbsp, etc.).
        """
        portions: list[FoodPortionBase] = []

        if serving_g and serving_g > 0:
            qty = item.get("serving_qty")
            unit = item.get("serving_unit") or "serving"
            label = f"{qty} {unit}" if qty is not None else str(unit)
            portions.append(
                FoodPortionBase(
                    label=label,
                    gram_weight=float(serving_g),
                    sort_order=0,
                )
            )

        for measure in item.get("alt_measures") or []:
            weight = cls._to_decimal(measure.get("serving_weight"))
            if not weight or weight <= 0:
                continue
            # Skip the default measure — already added above.
            if serving_g and abs(weight - serving_g) < Decimal("0.5"):
                continue
            qty = measure.get("qty")
            label_unit = measure.get("measure") or "serving"
            label = f"{qty} {label_unit}" if qty is not None else str(label_unit)
            portions.append(
                FoodPortionBase(
                    label=label,
                    gram_weight=float(weight),
                    sort_order=int(measure.get("seq") or len(portions)),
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
