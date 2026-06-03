"""Nutritionix-backed FoodSearchProvider.

Uses /v2/search/instant for search-as-you-type and /v2/search/item +
/v2/natural/nutrients for full-details lookups. The response shape for
detail endpoints is identical to the barcode endpoint, so we reuse the
parsing helpers from `barcode.nutritionix.NutritionixProvider`.

External IDs are namespaced because Nutritionix has two kinds of foods:
- branded: addressed by stable nix_item_id  ->  external_id = "branded:<id>"
- common:  no stable ID; addressed by food name  ->  external_id = "common:<name>"

`get_food_details` parses the prefix and routes to the right endpoint.
"""
from decimal import Decimal

import httpx

from app.config import settings
from app.providers.barcode.nutritionix import NutritionixProvider as _NxBarcode
from app.providers.food_search.base import FoodSearchProvider
from app.schemas.food import FoodItemCreate, FoodSearchResult


class NutritionixFoodSearchProvider(FoodSearchProvider):
    """Nutritionix food search via /v2/search/instant."""

    SEARCH_URL = "https://trackapi.nutritionix.com/v2/search/instant"
    ITEM_URL = "https://trackapi.nutritionix.com/v2/search/item"
    NATURAL_URL = "https://trackapi.nutritionix.com/v2/natural/nutrients"
    source = "nutritionix"

    async def search(self, query: str, page_size: int = 25) -> list[FoodSearchResult]:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                self.SEARCH_URL,
                params={"query": query},
                headers=self._headers(),
                timeout=15.0,
            )
            response.raise_for_status()
            data = response.json()

        results: list[FoodSearchResult] = []

        # Branded results come with at least nf_calories + serving_weight,
        # so we can populate calories_per_100g at search time.
        for item in data.get("branded") or []:
            nix_item_id = item.get("nix_item_id")
            if not nix_item_id:
                continue
            serving_g = _NxBarcode._to_decimal(item.get("serving_weight_grams"))
            calories_per_serving = _NxBarcode._to_decimal(item.get("nf_calories"))
            results.append(
                FoodSearchResult(
                    external_id=f"branded:{nix_item_id}",
                    source="nutritionix",
                    name=item.get("food_name") or "Unknown",
                    brand=item.get("brand_name"),
                    calories_per_100g=_NxBarcode._per_100g(
                        calories_per_serving, serving_g
                    ),
                )
            )

        # Common foods have no nutrition at search time. We still surface
        # them so the user can pick "skyr" generically and we fetch
        # nutrition via /v2/natural/nutrients on selection.
        for item in data.get("common") or []:
            food_name = item.get("food_name")
            if not food_name:
                continue
            results.append(
                FoodSearchResult(
                    external_id=f"common:{food_name}",
                    source="nutritionix",
                    name=food_name,
                    brand=None,
                )
            )

        return results[:page_size]

    async def get_food_details(self, external_id: str) -> FoodItemCreate | None:
        """Fetch full nutrition for a previously-returned search result.

        Branded IDs route to /v2/search/item?nix_item_id=...; common IDs
        route to /v2/natural/nutrients with the food name as the natural
        language query. Both endpoints return the same `foods[0]` shape
        as the barcode endpoint, so parsing reuses the barcode provider's
        classmethods.
        """
        if ":" not in external_id:
            return None
        kind, key = external_id.split(":", 1)

        async with httpx.AsyncClient() as client:
            if kind == "branded":
                response = await client.get(
                    self.ITEM_URL,
                    params={"nix_item_id": key},
                    headers=self._headers(),
                    timeout=15.0,
                )
            elif kind == "common":
                response = await client.post(
                    self.NATURAL_URL,
                    json={"query": key},
                    headers=self._headers(),
                    timeout=15.0,
                )
            else:
                return None

            if response.status_code == 404:
                return None
            response.raise_for_status()
            data = response.json()

        foods = data.get("foods") or []
        if not foods:
            return None
        item = foods[0]

        serving_g = _NxBarcode._to_decimal(item.get("serving_weight_grams"))
        full_nutrients = {
            n["attr_id"]: _NxBarcode._to_decimal(n.get("value"))
            for n in item.get("full_nutrients") or []
            if "attr_id" in n
        }
        nutrition = _NxBarcode._build_nutrition(item, full_nutrients, serving_g)
        portions = _NxBarcode._build_portions(item, serving_g)

        return FoodItemCreate(
            portions=portions,
            external_id=external_id,
            source="nutritionix",
            name=item.get("food_name") or "Unknown",
            brand=item.get("brand_name"),
            barcode=None,
            serving_size_g=float(serving_g) if serving_g else None,
            **nutrition,
        )

    # --- Helpers ---

    @staticmethod
    def _headers() -> dict[str, str]:
        return {
            "x-app-id": settings.nutritionix_app_id,
            "x-app-key": settings.nutritionix_api_key,
            "User-Agent": "CalorieTracker/1.0",
        }
