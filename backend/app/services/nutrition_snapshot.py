"""Compute the nutrition snapshot stored on logged/saved ingredients.

Per Architecture Principle 6, nutrition values are calculated once at log
time from the food's per-100g values and never recalculated on read. This
helper centralises the math so SavedMealService and DailyLogService can't
drift apart.
"""
from decimal import Decimal

from app.models import FoodItem


# (snapshot column on the ingredient row, per-100g column on FoodItem)
_SNAPSHOT_FIELDS = (
    ("calories", "calories_per_100g"),
    ("protein_g", "protein_per_100g"),
    ("carbs_g", "carbs_per_100g"),
    ("fat_g", "fat_per_100g"),
    ("fiber_g", "fiber_per_100g"),
    ("sodium_mg", "sodium_mg"),
    ("potassium_mg", "potassium_mg"),
    ("vitamin_c_mg", "vitamin_c_mg"),
    ("vitamin_d_ug", "vitamin_d_ug"),
    ("iron_mg", "iron_mg"),
    ("calcium_mg", "calcium_mg"),
    ("magnesium_mg", "magnesium_mg"),
    ("vitamin_b12_ug", "vitamin_b12_ug"),
    ("folate_ug", "folate_ug"),
)


def compute_snapshot(food: FoodItem, amount_g: Decimal) -> dict[str, Decimal | None]:
    """Return a dict of snapshot column → scaled nutrition value.

    Values come from the food's per-100g columns scaled by amount_g/100.
    Missing per-100g values become None on the snapshot too.
    """
    scale = Decimal(amount_g) / Decimal("100")
    out: dict[str, Decimal | None] = {}
    for snap_field, source_field in _SNAPSHOT_FIELDS:
        val = getattr(food, source_field)
        out[snap_field] = (val * scale).quantize(Decimal("0.01")) if val is not None else None
    return out
