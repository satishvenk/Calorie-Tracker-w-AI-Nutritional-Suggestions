from abc import ABC, abstractmethod

from app.schemas.food import FoodItemCreate, FoodSearchResult


class FoodSearchProvider(ABC):
    """Abstract base class for food search providers.

    Concrete providers MUST set the `source` class attribute to the string
    that appears in `FoodItem.source` rows they produce — used by the cache
    layer to look up previously-fetched items by (external_id, source).
    """

    source: str = ""

    @abstractmethod
    async def search(self, query: str, page_size: int = 25) -> list[FoodSearchResult]:
        """Search for food items by name.

        Args:
            query: Search query string
            page_size: Maximum number of results to return

        Returns:
            List of matching food items with basic nutrition info
        """
        ...

    @abstractmethod
    async def get_food_details(self, external_id: str) -> FoodItemCreate | None:
        """Get detailed nutrition data for a specific food item.

        Args:
            external_id: The external ID (e.g., USDA fdcId)

        Returns:
            Full food item data with all available nutrients, or None if not found
        """
        ...
