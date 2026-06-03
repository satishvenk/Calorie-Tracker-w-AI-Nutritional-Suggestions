"""Multi-source food search provider — fans search across N children in
parallel and merges results.

Each child is itself a FoodSearchProvider (USDA, Nutritionix, ...).
Multi-source rewrites the external_id of each result with a routing
prefix (`<source>::<raw_id>`) so a later get_food_details call can route
back to the right child. Cache rows are stored with the child's raw
external_id and source (multi-source is transparent to the cache layer
via the cache_key_for hook).
"""
import asyncio
import logging

from app.providers.food_search.base import FoodSearchProvider
from app.schemas.food import FoodItemCreate, FoodSearchResult

logger = logging.getLogger(__name__)


class MultiSourceFoodSearchProvider(FoodSearchProvider):
    """Fans out food search across multiple child providers in parallel."""

    source = "multi"
    _SEP = "::"

    def __init__(self, providers: list[FoodSearchProvider]):
        if not providers:
            raise ValueError(
                "MultiSourceFoodSearchProvider requires at least one child provider."
            )
        self._providers = providers
        self._by_source = {p.source: p for p in providers}

    async def search(self, query: str, page_size: int = 25) -> list[FoodSearchResult]:
        """Fan out to every child in parallel and interleave the results.

        Per-child request size matches the user-facing page_size so each
        child has a fair shot at the top slots after interleaving. If a
        child fails (network, rate limit, etc.) we drop it and continue
        with the rest — the endpoint never errors because one provider
        is down.
        """
        per_provider = await asyncio.gather(
            *[p.search(query, page_size) for p in self._providers],
            return_exceptions=True,
        )

        cleaned: list[list[FoodSearchResult]] = []
        for prov, results in zip(self._providers, per_provider):
            if isinstance(results, Exception):
                logger.warning(
                    "Multi-source: child %r failed: %s", prov.source, results
                )
                cleaned.append([])
                continue
            # Rewrite external_id to include the source prefix so
            # get_food_details can route back to this child.
            cleaned.append(
                [
                    r.model_copy(
                        update={"external_id": f"{prov.source}{self._SEP}{r.external_id}"}
                    )
                    for r in results
                ]
            )

        return _interleave(cleaned)[:page_size]

    async def get_food_details(self, external_id: str) -> FoodItemCreate | None:
        """Route to the right child based on the source prefix in external_id."""
        source, raw_id = self._unwrap(external_id)
        if source is None:
            return None
        child = self._by_source.get(source)
        if child is None:
            logger.warning(
                "Multi-source: no child for source=%r; configured: %r",
                source,
                list(self._by_source),
            )
            return None
        return await child.get_food_details(raw_id)

    def cache_key_for(self, external_id: str) -> tuple[str, str]:
        """Override: return the child's (raw_external_id, source) so cache
        rows are shared between multi-source and single-source lookups
        of the same underlying food."""
        source, raw_id = self._unwrap(external_id)
        if source is None:
            return (external_id, self.source)
        return (raw_id, source)

    @classmethod
    def _unwrap(cls, external_id: str) -> tuple[str | None, str]:
        if cls._SEP not in external_id:
            return (None, external_id)
        source, raw_id = external_id.split(cls._SEP, 1)
        return (source, raw_id)


def _interleave(per_provider: list[list[FoodSearchResult]]) -> list[FoodSearchResult]:
    """Round-robin interleave: take result[0] from each child, then
    result[1] from each, and so on. Empty child lists are skipped. Output
    length is the sum of all child lengths.
    """
    if not per_provider:
        return []
    merged: list[FoodSearchResult] = []
    max_len = max((len(r) for r in per_provider), default=0)
    for i in range(max_len):
        for results in per_provider:
            if i < len(results):
                merged.append(results[i])
    return merged
