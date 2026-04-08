from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import FoodItem
from app.providers.barcode.base import BarcodeProvider
from app.providers.barcode.nutritionix import NutritionixProvider
from app.providers.barcode.open_food_facts import OpenFoodFactsProvider
from app.providers.food_search.base import FoodSearchProvider
from app.providers.food_search.usda import USDAProvider
from app.schemas.food import FoodItemCreate, FoodItemResponse, FoodSearchResponse, FoodSearchResult


def get_food_search_provider() -> FoodSearchProvider:
    """Get the configured food search provider."""
    return USDAProvider()


def get_barcode_provider() -> BarcodeProvider:
    """Get the configured barcode lookup provider."""
    if settings.barcode_provider == "nutritionix":
        return NutritionixProvider()
    return OpenFoodFactsProvider()


class FoodService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.provider = get_food_search_provider()

    async def search(self, query: str, page_size: int = 25) -> FoodSearchResponse:
        """Search for food items via external provider."""
        results = await self.provider.search(query, page_size)
        return FoodSearchResponse(results=results, total=len(results))

    async def get_by_id(self, food_id: int) -> FoodItem | None:
        """Get a cached food item by its internal ID."""
        result = await self.db.execute(select(FoodItem).where(FoodItem.id == food_id))
        return result.scalar_one_or_none()

    async def get_by_external_id(self, external_id: str, source: str) -> FoodItem | None:
        """Get a cached food item by its external ID and source."""
        result = await self.db.execute(
            select(FoodItem).where(
                FoodItem.external_id == external_id,
                FoodItem.source == source,
            )
        )
        return result.scalar_one_or_none()

    async def get_or_fetch(self, external_id: str) -> FoodItem | None:
        """Get a food item from cache or fetch from provider and cache it.

        This is the main entry point for getting detailed food data.
        It checks the local cache first, and if not found, fetches from
        the provider and stores in the database.
        """
        # Check cache first
        cached = await self.get_by_external_id(external_id, "usda")
        if cached:
            return cached

        # Fetch from provider
        food_data = await self.provider.get_food_details(external_id)
        if not food_data:
            return None

        # Create and cache the food item
        food_item = FoodItem(
            external_id=food_data.external_id,
            source=food_data.source,
            name=food_data.name,
            brand=food_data.brand,
            barcode=food_data.barcode,
            serving_size_g=food_data.serving_size_g,
            calories_per_100g=food_data.calories_per_100g,
            protein_per_100g=food_data.protein_per_100g,
            carbs_per_100g=food_data.carbs_per_100g,
            fat_per_100g=food_data.fat_per_100g,
            fiber_per_100g=food_data.fiber_per_100g,
            sugar_per_100g=food_data.sugar_per_100g,
            sodium_mg=food_data.sodium_mg,
            potassium_mg=food_data.potassium_mg,
            calcium_mg=food_data.calcium_mg,
            iron_mg=food_data.iron_mg,
            magnesium_mg=food_data.magnesium_mg,
            zinc_mg=food_data.zinc_mg,
            vitamin_c_mg=food_data.vitamin_c_mg,
            vitamin_d_ug=food_data.vitamin_d_ug,
            vitamin_b12_ug=food_data.vitamin_b12_ug,
            folate_ug=food_data.folate_ug,
        )

        self.db.add(food_item)
        await self.db.flush()
        await self.db.refresh(food_item)

        return food_item

    async def get_or_fetch_by_barcode(self, barcode: str) -> FoodItem | None:
        """Get a food item by barcode from cache, or fetch from barcode provider and cache it."""
        # Check cache first
        result = await self.db.execute(
            select(FoodItem).where(FoodItem.barcode == barcode)
        )
        cached = result.scalar_one_or_none()
        if cached:
            return cached

        # Fetch from provider
        provider = get_barcode_provider()
        food_data = await provider.lookup(barcode)
        if not food_data:
            return None

        # Cache and return
        food_item = FoodItem(
            external_id=food_data.external_id,
            source=food_data.source,
            name=food_data.name,
            brand=food_data.brand,
            barcode=food_data.barcode,
            serving_size_g=food_data.serving_size_g,
            calories_per_100g=food_data.calories_per_100g,
            protein_per_100g=food_data.protein_per_100g,
            carbs_per_100g=food_data.carbs_per_100g,
            fat_per_100g=food_data.fat_per_100g,
            fiber_per_100g=food_data.fiber_per_100g,
            sugar_per_100g=food_data.sugar_per_100g,
            sodium_mg=food_data.sodium_mg,
            potassium_mg=food_data.potassium_mg,
            calcium_mg=food_data.calcium_mg,
            iron_mg=food_data.iron_mg,
            magnesium_mg=food_data.magnesium_mg,
            zinc_mg=food_data.zinc_mg,
            vitamin_c_mg=food_data.vitamin_c_mg,
            vitamin_d_ug=food_data.vitamin_d_ug,
            vitamin_b12_ug=food_data.vitamin_b12_ug,
            folate_ug=food_data.folate_ug,
        )

        self.db.add(food_item)
        await self.db.flush()
        await self.db.refresh(food_item)

        return food_item
