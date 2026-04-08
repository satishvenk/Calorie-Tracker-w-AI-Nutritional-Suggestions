from app.providers.barcode.base import BarcodeProvider
from app.schemas.food import FoodItemCreate


class NutritionixProvider(BarcodeProvider):
    """Nutritionix barcode lookup provider. Not yet implemented."""

    async def lookup(self, barcode: str) -> FoodItemCreate | None:
        raise NotImplementedError(
            "Nutritionix provider is not yet implemented. "
            "Set BARCODE_PROVIDER=open_food_facts in your .env file."
        )
