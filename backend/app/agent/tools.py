"""Tools the logging agent can call.

Every tool here is read-only or propose-only (AGENT_PSEUDOCODE.md
invariant 3). There is deliberately no tool that writes to the daily log:
that only happens when the user taps Confirm in the app.

Each tool returns a ToolResult:
- `content`: JSON text that goes back to the model as the tool result.
- `blocks`: structured UI blocks for the app, collected by the loop. The
  model never sees these and never writes them.
"""
import json
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import date as date_type
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import MealType
from app.schemas.agent import AgentBlock
from app.services.food_service import FoodService
from app.services.nutrition_snapshot import compute_snapshot  # noqa: F401  (re-exported for tests)
from app.services.preview_service import (
    PreviewError,
    PreviewService,
    PreviewView,
    build_preview_block,
)

logger = logging.getLogger(__name__)

# Over-fetch because we filter after the provider call (providers can't
# filter on calories), then trim to what the model needs to choose from.
SEARCH_PAGE_SIZE = 25
MAX_SEARCH_RESULTS = 5
# Provider text flows into the model's context. Clip it so a long
# injected description can't take over (see DECISIONS.md D4 notes).
_MAX_NAME_CHARS = 100
_MAX_BRAND_CHARS = 60


@dataclass
class ToolContext:
    db: AsyncSession
    conversation_id: str
    food_service: FoodService | None = None

    def __post_init__(self) -> None:
        if self.food_service is None:
            self.food_service = FoodService(self.db)


@dataclass
class ToolResult:
    content: str
    blocks: list[AgentBlock] = field(default_factory=list)
    is_error: bool = False
    # Set when this call superseded a preview, so the loop can drop that
    # preview's card if it was created earlier in the same turn.
    replaced_preview_id: str | None = None


ToolHandler = Callable[[ToolContext, dict[str, Any]], Awaitable[ToolResult]]


def _json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False)


def _error(message: str) -> ToolResult:
    return ToolResult(content=_json({"error": message}), is_error=True)


def _clip(text: str | None, limit: int) -> str | None:
    if text is None:
        return None
    return text if len(text) <= limit else text[: limit - 1] + "…"


# ----------------------------------------------------------------------
# search_food_provider
# ----------------------------------------------------------------------
SEARCH_FOOD_PROVIDER_SCHEMA = {
    "name": "search_food_provider",
    "description": (
        "Search the food database for ONE food. Call it once per food: for "
        "'a burrito and a skyr' make two separate calls. Returns up to 5 "
        "entries, each with an external_id, name, brand and calories/macros "
        "per 100g. Entries with no calorie data are hidden; hidden_count and "
        "reason tell you when that happened (reason is 'none_found' when the "
        "query matched nothing, 'all_missing_calories' when matches existed "
        "but none were usable). This tool never logs anything."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "A short food name to search for, e.g. 'skyr' or 'chicken burrito'.",
            }
        },
        "required": ["query"],
    },
}


async def search_food_provider(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    query = str(args.get("query", "")).strip()
    if not query:
        return _error("query is required.")

    response = await ctx.food_service.search(query, page_size=SEARCH_PAGE_SIZE)
    results = response.results
    # 0 kcal is real data (water, black coffee): test for None, not truthiness.
    usable = [r for r in results if r.calories_per_100g is not None]

    if not usable:
        if not results:
            return ToolResult(
                content=_json(
                    {
                        "message": f"No results found for '{query}'.",
                        "results": [],
                        "hidden_count": 0,
                        "reason": "none_found",
                    }
                )
            )
        return ToolResult(
            content=_json(
                {
                    "message": f"Found results for '{query}' but none had calorie data.",
                    "results": [],
                    "hidden_count": len(results),
                    "reason": "all_missing_calories",
                }
            )
        )

    shown = [
        {
            "external_id": r.external_id,
            "source": r.source,
            "name": _clip(r.name, _MAX_NAME_CHARS),
            "brand": _clip(r.brand, _MAX_BRAND_CHARS),
            "calories_per_100g": r.calories_per_100g,
            "protein_per_100g": r.protein_per_100g,
            "carbs_per_100g": r.carbs_per_100g,
            "fat_per_100g": r.fat_per_100g,
        }
        for r in usable[:MAX_SEARCH_RESULTS]
    ]
    return ToolResult(
        content=_json(
            {
                "message": "Found the following entries.",
                "results": shown,
                "hidden_count": len(results) - len(usable),
                "reason": None,
            }
        )
    )


# ----------------------------------------------------------------------
# log_food_preview
# ----------------------------------------------------------------------
LOG_FOOD_PREVIEW_SCHEMA = {
    "name": "log_food_preview",
    "description": (
        "Create a preview of ONE food item for the user to confirm. NOTHING is "
        "saved until the user taps Confirm on the card, which the app shows "
        "automatically, so never tell the user it has been logged. Use an "
        "external_id from search_food_provider results. serving_type is "
        "'grams' or a portion name such as 'tbsp', 'cup' or 'burrito'; "
        "serving_count is how many of that unit. If the portion name doesn't "
        "match, the error lists the portions this food has. To change a card "
        "that already exists (different food or amount), call this again "
        "with replaces_preview_id set to that card's preview_id. Only a "
        "card whose status is pending or approved can be replaced."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "external_id": {"type": "string", "description": "From a search result."},
            "serving_type": {
                "type": "string",
                "description": "'grams' or a portion name, e.g. 'tbsp'.",
            },
            "serving_count": {"type": "number", "description": "How many of serving_type."},
            "meal_type": {
                "type": "string",
                "enum": [m.value for m in MealType],
            },
            "date": {"type": "string", "description": "YYYY-MM-DD."},
            "replaces_preview_id": {
                "type": "string",
                "description": (
                    "Only when changing an existing card: the preview_id of the "
                    "card being replaced. Omit for a new item."
                ),
            },
        },
        "required": ["external_id", "serving_type", "serving_count", "meal_type", "date"],
    },
}


async def log_food_preview(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    try:
        meal_type = MealType(str(args.get("meal_type", "")).strip().lower())
    except ValueError:
        return _error(f"meal_type must be one of {[m.value for m in MealType]}.")
    try:
        log_date = date_type.fromisoformat(str(args.get("date", "")).strip())
    except ValueError:
        return _error("date must be in YYYY-MM-DD format.")

    external_id = str(args.get("external_id", "")).strip()
    serving_type = str(args.get("serving_type", "")).strip()
    if not external_id or not serving_type:
        return _error("external_id and serving_type are required.")
    try:
        serving_count = float(args.get("serving_count"))
    except (TypeError, ValueError):
        return _error("serving_count must be a number.")
    replaces = args.get("replaces_preview_id") or None

    service = PreviewService(ctx.db, ctx.food_service)
    try:
        preview, food = await service.create_preview(
            conversation_id=ctx.conversation_id,
            external_id=external_id,
            serving_type=serving_type,
            serving_count=serving_count,
            meal_type=meal_type,
            log_date=log_date,
            replaces_preview_id=replaces,
        )
    except PreviewError as e:
        return _error(e.message)

    nutrition = preview.nutrition
    summary = {
        "message": (
            "Preview created. It is waiting for the user to confirm on the "
            "card. Nothing is logged yet."
        ),
        "preview_id": preview.id,
        "food": food.name,
        "amount_g": float(preview.amount_g),
        "meal_type": meal_type.value,
        "date": log_date.isoformat(),
        "calories": nutrition.get("calories"),
        "protein_g": nutrition.get("protein_g"),
        "carbs_g": nutrition.get("carbs_g"),
        "fat_g": nutrition.get("fat_g"),
    }
    return ToolResult(
        content=_json(summary),
        blocks=[build_preview_block(preview, food)],
        replaced_preview_id=replaces,
    )


# ----------------------------------------------------------------------
# get_preview
# ----------------------------------------------------------------------
GET_PREVIEW_SCHEMA = {
    "name": "get_preview",
    "description": (
        "Read the current state of a food card by its preview_id. Read-only: "
        "it changes nothing and shows the user nothing. Call it before you "
        "change or answer questions about an existing card, because the user "
        "may have edited it in the app since you made it. Returns the "
        "card's status (pending, approved, completed, rejected, superseded "
        "or expired), food, amount, meal, date and nutrition. If the card "
        "was superseded, 'newest_preview' is the card that replaced it "
        "(following any later replacements), and 'preview' still holds the "
        "old card's own values."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "preview_id": {
                "type": "string",
                "description": "The preview_id of a card you created earlier.",
            }
        },
        "required": ["preview_id"],
    },
}


def _view_payload(view: PreviewView) -> dict[str, Any]:
    p = view.preview
    nutrition = p.nutrition or {}
    return {
        "preview_id": p.id,
        "status": view.status,
        "food": _clip(view.food.name, _MAX_NAME_CHARS),
        "brand": _clip(view.food.brand, _MAX_BRAND_CHARS),
        "amount_g": float(p.amount_g),
        "portion_label": p.portion_label,
        "portion_quantity": (
            float(p.portion_quantity) if p.portion_quantity is not None else None
        ),
        "meal_type": p.meal_type.value,
        "date": p.log_date.isoformat(),
        "calories": nutrition.get("calories"),
        "protein_g": nutrition.get("protein_g"),
        "carbs_g": nutrition.get("carbs_g"),
        "fat_g": nutrition.get("fat_g"),
    }


async def get_preview(ctx: ToolContext, args: dict[str, Any]) -> ToolResult:
    preview_id = str(args.get("preview_id", "")).strip()
    if not preview_id:
        return _error("preview_id is required.")

    service = PreviewService(ctx.db, ctx.food_service)
    try:
        lookup = await service.get_preview(preview_id, ctx.conversation_id)
    except PreviewError as e:
        return _error(e.message)

    payload: dict[str, Any] = {"preview": _view_payload(lookup.own)}
    if lookup.newest is not None:
        payload["newest_preview"] = _view_payload(lookup.newest)
    elif lookup.own.status == "superseded":
        payload["message"] = (
            "This card was replaced but the newer card could not be found."
        )
    # No UI block: the card is already on screen, a block would duplicate it.
    return ToolResult(content=_json(payload))


# ----------------------------------------------------------------------
# Registry
# ----------------------------------------------------------------------
@dataclass(frozen=True)
class ToolSpec:
    schema: dict[str, Any]
    handler: ToolHandler


TOOLS: dict[str, ToolSpec] = {
    "search_food_provider": ToolSpec(SEARCH_FOOD_PROVIDER_SCHEMA, search_food_provider),
    "log_food_preview": ToolSpec(LOG_FOOD_PREVIEW_SCHEMA, log_food_preview),
    "get_preview": ToolSpec(GET_PREVIEW_SCHEMA, get_preview),
}

# The tool menu sent to the model on every call.
TOOL_CATALOG: list[dict[str, Any]] = [spec.schema for spec in TOOLS.values()]
