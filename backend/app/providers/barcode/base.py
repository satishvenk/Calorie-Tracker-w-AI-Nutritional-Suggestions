from abc import ABC, abstractmethod

from app.schemas.food import FoodItemCreate


class BarcodeProvider(ABC):
    """Abstract base class for barcode lookup providers."""

    @abstractmethod
    async def lookup(self, barcode: str) -> FoodItemCreate | None:
        """Look up a food item by barcode.

        Args:
            barcode: The product barcode (EAN-13, UPC-A, EAN-8)

        Returns:
            FoodItemCreate with all available nutrition data, or None if not found
        """
        ...
