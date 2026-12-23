from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import FoodItem, FoodPortion
from app.providers.barcode.base import BarcodeProvider
from app.providers.barcode.nutritionix import NutritionixProvider
from app.providers.barcode.open_food_facts import OpenFoodFactsProvider
from app.providers.food_search.base import FoodSearchProvider
from app.providers.food_search.multi import MultiSourceFoodSearchProvider
from app.providers.food_search.nutritionix import NutritionixFoodSearchProvider
from app.providers.food_search.usda import USDAProvider
from app.schemas.food import FoodItemCreate, FoodSearchResponse, FoodSearchResult


def _build_food_search_provider(name: str) -> FoodSearchProvider:
    if name == "nutritionix":
        return NutritionixFoodSearchProvider()
    if name == "usda":
        return USDAProvider()
    raise ValueError(
        f"Unsupported food_search_provider={name!r}. "
        "Set FOOD_SEARCH_PROVIDERS=usda or nutritionix in your .env."
    )


def get_food_search_provider() -> FoodSearchProvider:
    """Get the configured food search provider.

    Single value in FOOD_SEARCH_PROVIDERS returns that provider directly.
    Multiple values wrap them in a MultiSourceFoodSearchProvider that
    fans out search calls in parallel and interleaves results.
    """
    names = settings.food_search_providers or ["usda"]
    instances = [_build_food_search_provider(n) for n in names]
    if len(instances) == 1:
        return instances[0]
    return MultiSourceFoodSearchProvider(instances)


def get_barcode_provider() -> BarcodeProvider:
    """Get the configured barcode lookup provider."""
    if settings.barcode_provider == "nutritionix":
        return NutritionixProvider()
    return OpenFoodFactsProvider()


# Columns we copy from FoodItemCreate → FoodItem. Centralised so the two
# write-through paths (search and barcode) can't drift.
_FOOD_ITEM_FIELDS = (
    "external_id",
    "source",
    "name",
    "brand",
    "barcode",
    "serving_size_g",
    "calories_per_100g",
    "protein_per_100g",
    "carbs_per_100g",
    "fat_per_100g",
    "fiber_per_100g",
    "sugar_per_100g",
    "sodium_mg",
    "potassium_mg",
    "calcium_mg",
    "iron_mg",
    "magnesium_mg",
    "zinc_mg",
    "vitamin_c_mg",
    "vitamin_d_ug",
    "vitamin_b12_ug",
    "folate_ug",
)


def _build_food_item(food_data: FoodItemCreate) -> FoodItem:
    """Construct a FoodItem ORM instance with portions attached."""
    item = FoodItem(**{f: getattr(food_data, f) for f in _FOOD_ITEM_FIELDS})
    item.portions = [
        FoodPortion(
            label=p.label,
            gram_weight=p.gram_weight,
            sort_order=p.sort_order,
        )
        for p in food_data.portions
    ]
    return item


class FoodService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.provider = get_food_search_provider()

    async def search(self, query: str, page_size: int = 25) -> FoodSearchResponse:
        """Search for food items via external provider."""
        results = await self.provider.search(query, page_size)
        return FoodSearchResponse(results=results, total=len(results))

    async def search_local(self, query: str, page_size: int = 25) -> FoodSearchResponse:
        """Search the local food_items cache via ILIKE on name and brand.

        Returns previously cached foods instantly without hitting any external
        API. Most-recently-added first (ORDER BY id DESC — id is monotonic so
        this proxies created_at without a separate index).
        """
        pattern = f"%{query}%"
        result = await self.db.execute(
            select(FoodItem)
            .where(
                and_(
                    or_(
                        FoodItem.name.ilike(pattern),
                        FoodItem.brand.ilike(pattern),
                    ),
                    FoodItem.external_id.is_not(None),
                    FoodItem.source.is_not(None),
                )
            )
            .order_by(FoodItem.id.desc())
            .limit(page_size)
        )
        items = result.scalars().all()

        results = [
            FoodSearchResult(
                external_id=item.external_id,
                source=item.source,
                name=item.name,
                brand=item.brand,
                calories_per_100g=(
                    float(item.calories_per_100g)
                    if item.calories_per_100g is not None else None
                ),
                protein_per_100g=(
                    float(item.protein_per_100g)
                    if item.protein_per_100g is not None else None
                ),
                carbs_per_100g=(
                    float(item.carbs_per_100g)
                    if item.carbs_per_100g is not None else None
                ),
                fat_per_100g=(
                    float(item.fat_per_100g)
                    if item.fat_per_100g is not None else None
                ),
            )
            for item in items
        ]
        return FoodSearchResponse(results=results, total=len(results))

    async def get_by_id(self, food_id: int) -> FoodItem | None:
        """Get a cached food item (with portions) by its internal ID."""
        result = await self.db.execute(
            select(FoodItem)
            .options(selectinload(FoodItem.portions))
            .where(FoodItem.id == food_id)
        )
        return result.scalar_one_or_none()

    async def get_by_external_id(self, external_id: str, source: str) -> FoodItem | None:
        """Get a cached food item by its external ID and source."""
        result = await self.db.execute(
            select(FoodItem)
            .options(selectinload(FoodItem.portions))
            .where(
                FoodItem.external_id == external_id,
                FoodItem.source == source,
            )
        )
        return result.scalar_one_or_none()

    async def get_or_fetch(self, external_id: str) -> FoodItem | None:
        """Get a food item from cache or fetch from the configured search
        provider and cache it.

        Portions returned by the provider are persisted alongside the
        nutrition row in the same flush — they share the food's lifetime.
        Cache lookup uses the provider's declared `source` so Nutritionix
        and USDA cache rows are kept separate even when they share an
        external_id format.
        """
        raw_id, source = self.provider.cache_key_for(external_id)
        cached = await self.get_by_external_id(raw_id, source)
        if cached:
            return cached

        food_data = await self.provider.get_food_details(external_id)
        if not food_data:
            return None

        food_item = _build_food_item(food_data)
        self.db.add(food_item)
        await self.db.flush()
        # Reload the columns: the provider's values are floats until read back
        # from the database as Decimals, which the nutrition maths needs.
        await self.db.refresh(food_item)
        await self.db.refresh(food_item, attribute_names=["portions"])
        return food_item

    async def get_or_fetch_by_barcode(self, barcode: str) -> FoodItem | None:
        """Get a food item by barcode from cache, or fetch and cache it."""
        result = await self.db.execute(
            select(FoodItem)
            .options(selectinload(FoodItem.portions))
            .where(FoodItem.barcode == barcode)
        )
        cached = result.scalar_one_or_none()
        if cached:
            return cached

        provider = get_barcode_provider()
        food_data = await provider.lookup(barcode)
        if not food_data:
            return None

        food_item = _build_food_item(food_data)
        self.db.add(food_item)
        await self.db.flush()
        await self.db.refresh(food_item, attribute_names=["portions"])
        return food_item
