"""Response shapes for the agent layer.

The app receives the model's final text plus a list of typed UI blocks.
Blocks are built by our code from tool results, never parsed out of model
text. Today there is one block type (food_preview); the app switches on
`type` and ignores types it doesn't know.
"""
from typing import Literal

from pydantic import BaseModel


class PreviewPortion(BaseModel):
    """A portion option for the card's dropdown (label plus grams)."""
    label: str
    gram_weight: float


class FoodPreviewData(BaseModel):
    preview_id: str
    status: str
    food_name: str
    brand: str | None = None
    amount_g: float
    portion_label: str | None = None
    portion_quantity: float | None = None
    meal_type: str
    date: str
    # Computed in code from per-100g values; None where the food has no data.
    nutrition: dict[str, float | None]
    portions: list[PreviewPortion] = []


class FoodPreviewBlock(BaseModel):
    type: Literal["food_preview"] = "food_preview"
    data: FoodPreviewData


# Add new block classes here and widen this alias as block types appear.
AgentBlock = FoodPreviewBlock


class AgentTurnUsage(BaseModel):
    steps: int = 0
    tool_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
    latency_ms: float = 0.0


class AgentTurnResponse(BaseModel):
    text: str
    blocks: list[AgentBlock] = []
    # Set when the turn could not finish (e.g. MAX_STEPS reached).
    error: str | None = None
    usage: AgentTurnUsage = AgentTurnUsage()
