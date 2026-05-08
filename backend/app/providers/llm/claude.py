"""Claude implementation of LLMProvider via the official anthropic SDK.

The system prompt is marked cacheable so repeat calls only pay for the
variable user message. Output is parsed strictly as JSON; malformed
responses fall back to an empty result rather than propagating up.
"""
import json
import logging

from anthropic import APIError, AsyncAnthropic

from app.config import settings
from app.providers.llm.base import LLMProvider
from app.providers.llm.prompts import (
    NUTRIENT_GAPS_SYSTEM_PROMPT,
    NUTRIENT_GAPS_USER_TEMPLATE,
    SUGGEST_MEALS_SYSTEM_PROMPT,
    SUGGEST_MEALS_USER_TEMPLATE,
)
from app.schemas.nutrient_gaps import (
    MealHistory,
    NutrientFlags,
    NutrientGapsResult,
    ProfileSummary,
    SuggestMealsResult,
)

logger = logging.getLogger(__name__)

# Conservative budget for nutrient-gap responses (short structured JSON).
_MAX_TOKENS_GAPS = 1024
# Suggest-meals carries ingredient lists + macro estimates and tweaks
# referencing meal history, so it needs more headroom.
_MAX_TOKENS_SUGGEST = 2048


class ClaudeLLMProvider(LLMProvider):
    def __init__(self) -> None:
        self._client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._model = settings.claude_model

    async def analyze_nutrient_gaps(
        self,
        flags: NutrientFlags,
        profile: ProfileSummary,
    ) -> NutrientGapsResult:
        user_message = NUTRIENT_GAPS_USER_TEMPLATE.format(
            profile_json=profile.model_dump_json(indent=2, exclude_none=True),
            flags_json=flags.model_dump_json(indent=2),
        )

        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=_MAX_TOKENS_GAPS,
                system=[
                    {
                        "type": "text",
                        "text": NUTRIENT_GAPS_SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_message}],
            )
        except APIError as e:
            logger.exception("Claude API error during nutrient-gap analysis: %s", e)
            return _empty_gaps_result(
                "We could not generate suggestions right now. Please try again."
            )

        text = _extract_text(response)
        return _parse_gaps_result(text)

    async def suggest_meals(
        self,
        flags: NutrientFlags,
        profile: ProfileSummary,
        meal_history: MealHistory,
        lookback_days: int,
    ) -> SuggestMealsResult:
        user_message = SUGGEST_MEALS_USER_TEMPLATE.format(
            profile_json=profile.model_dump_json(indent=2, exclude_none=True),
            flags_json=flags.model_dump_json(indent=2),
            meal_history_json=meal_history.model_dump_json(indent=2),
            lookback_days=lookback_days,
        )

        try:
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=_MAX_TOKENS_SUGGEST,
                system=[
                    {
                        "type": "text",
                        "text": SUGGEST_MEALS_SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[{"role": "user", "content": user_message}],
            )
        except APIError as e:
            logger.exception("Claude API error during meal suggestions: %s", e)
            return _empty_suggest_result(
                "We could not generate suggestions right now. Please try again."
            )

        text = _extract_text(response)
        return _parse_suggest_result(text)


def _extract_text(response) -> str:
    """Concatenate text blocks from the response. Claude can return
    multiple content blocks even for a JSON-only request, though in
    practice it is one text block."""
    parts = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    return "".join(parts).strip()


def _parse_gaps_result(text: str) -> NutrientGapsResult:
    payload = _extract_json(text)
    if payload is None:
        logger.warning("Claude returned non-JSON response: %r", text[:500])
        return _empty_gaps_result(
            "We had trouble reading the suggestions. Please try again."
        )

    try:
        return NutrientGapsResult.model_validate(payload)
    except Exception as e:
        logger.warning(
            "Claude response failed schema validation: %s; payload=%r",
            e,
            payload,
        )
        return _empty_gaps_result(
            "We had trouble reading the suggestions. Please try again."
        )


def _parse_suggest_result(text: str) -> SuggestMealsResult:
    payload = _extract_json(text)
    if payload is None:
        logger.warning("Claude returned non-JSON suggest-meals response: %r", text[:500])
        return _empty_suggest_result(
            "We had trouble reading the suggestions. Please try again."
        )

    try:
        return SuggestMealsResult.model_validate(payload)
    except Exception as e:
        logger.warning(
            "Claude suggest-meals response failed schema validation: %s; payload=%r",
            e,
            payload,
        )
        return _empty_suggest_result(
            "We had trouble reading the suggestions. Please try again."
        )


def _extract_json(text: str) -> dict | None:
    """Tolerant JSON extractor.

    Claude sometimes wraps JSON in ``` fences or adds a sentence of
    preamble despite the system prompt. Try in order: full text,
    fenced block, first { ... last } substring.
    """
    if not text:
        return None

    # Try the whole thing first.
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Strip ```json or ``` fences if present.
    fenced = text.strip()
    for prefix in ("```json", "```"):
        if fenced.startswith(prefix):
            fenced = fenced[len(prefix):].lstrip("\n")
            if fenced.endswith("```"):
                fenced = fenced[:-3].rstrip()
            try:
                return json.loads(fenced)
            except json.JSONDecodeError:
                break

    # Last resort: pull out the substring between the first { and last }.
    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last > first:
        try:
            return json.loads(text[first:last + 1])
        except json.JSONDecodeError:
            pass

    return None


def _empty_gaps_result(summary: str) -> NutrientGapsResult:
    return NutrientGapsResult(summary=summary, suggestions=[])


def _empty_suggest_result(summary: str) -> SuggestMealsResult:
    return SuggestMealsResult(
        summary=summary,
        new_meal_suggestions=[],
        meal_tweaks=[],
    )
