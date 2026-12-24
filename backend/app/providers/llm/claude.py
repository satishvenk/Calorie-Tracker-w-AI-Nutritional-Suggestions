"""Claude implementation of LLMProvider via the official anthropic SDK.

The system prompt is marked cacheable so repeat calls only pay for the
variable user message. Output is parsed strictly as JSON; malformed
responses fall back to an empty result rather than propagating up.
"""
import json
import logging
import time

from anthropic import APIError, AsyncAnthropic

from app.config import settings
from app.providers.llm.base import LLMProvider
from app.providers.llm.prompts import (
    SUGGEST_MEALS_NUTRITIONAL_CONTEXT_HEADER,
    SUGGEST_MEALS_SYSTEM_PROMPT,
    SUGGEST_MEALS_USER_TEMPLATE,
)
from app.providers.rag import RetrievedChunk, get_rag_provider
from app.schemas.nutrient_gaps import (
    MealHistory,
    NutrientFlags,
    ProfileSummary,
    SuggestMealsResult,
)

logger = logging.getLogger(__name__)

# Suggest-meals carries ingredient lists + macro estimates and tweaks
# referencing meal history, so the response needs some headroom. Sonnet 5.6
# always thinks first and that counts toward this limit: at 2048, 23 of 30
# eval cases were cut off mid-JSON. The longest full answer was 2,885 tokens.
_MAX_TOKENS_SUGGEST = 16000


class ClaudeLLMProvider(LLMProvider):
    def __init__(self) -> None:
        self._client = AsyncAnthropic(api_key=settings.anthropic_api_key)
        self._model = settings.claude_model
        # RAG is purely additive — a construction failure (e.g. missing
        # OPENAI_API_KEY, missing chroma_db) must not break the endpoint.
        try:
            self._rag = get_rag_provider()
        except Exception as e:
            logger.warning(
                "RAG provider construction failed; suggest_meals will run "
                "without retrieval context: %s", e,
            )
            self._rag = None

    async def suggest_meals(
        self,
        flags: NutrientFlags,
        profile: ProfileSummary,
        meal_history: MealHistory,
        lookback_days: int,
    ) -> SuggestMealsResult:
        chunks = await self._retrieve_context(flags)

        user_message = SUGGEST_MEALS_USER_TEMPLATE.format(
            nutritional_context=_format_nutritional_context(chunks),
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

    async def _retrieve_context(self, flags: NutrientFlags) -> list[RetrievedChunk]:
        """Run RAG retrieval against active gaps. Never raises.

        Returns an empty list when RAG is unavailable, the user has no
        flagged gaps, or retrieval itself fails. The caller renders an
        empty context block in those cases.
        """
        if self._rag is None:
            return []
        query = _build_retrieval_query(flags)
        if query is None:
            return []
        started = time.perf_counter()
        try:
            chunks = await self._rag.retrieve(query)
        except Exception as e:
            logger.warning("RAG retrieval failed; continuing without context: %s", e)
            return []
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "RAG retrieval: %d chunks in %.0fms for query=%r",
            len(chunks), elapsed_ms, query[:120],
        )
        return chunks


def _build_retrieval_query(flags: NutrientFlags) -> str | None:
    """Build a free-text retrieval query from active nutrient flags.

    Returns None when there are no deficiencies or exceedances — nothing
    to retrieve context for.
    """
    parts = [
        f"{_humanize_nutrient(f.nutrient)} deficiency dietary sources"
        for f in flags.deficiencies
    ]
    parts.extend(
        f"{_humanize_nutrient(f.nutrient)} excess intake reduction"
        for f in flags.exceedances
    )
    return ", ".join(parts) if parts else None


def _humanize_nutrient(key: str) -> str:
    return key.replace("_", " ")


def _format_nutritional_context(chunks: list[RetrievedChunk]) -> str:
    """Format retrieved chunks as a NUTRITIONAL CONTEXT block.

    Returns empty string when chunks is empty so the user message does
    not end up with a header but no body.
    """
    if not chunks:
        return ""
    parts = [SUGGEST_MEALS_NUTRITIONAL_CONTEXT_HEADER]
    for i, chunk in enumerate(chunks, 1):
        page_str = f" (page {chunk.page})" if chunk.page is not None else ""
        parts.append(f"[{i}] {chunk.source}{page_str}\n{chunk.text}\n\n")
    return "".join(parts)


def _extract_text(response) -> str:
    """Concatenate text blocks from the response. Claude can return
    multiple content blocks even for a JSON-only request, though in
    practice it is one text block."""
    parts = []
    for block in response.content:
        if getattr(block, "type", None) == "text":
            parts.append(block.text)
    return "".join(parts).strip()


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


def _empty_suggest_result(summary: str) -> SuggestMealsResult:
    return SuggestMealsResult(
        summary=summary,
        new_meal_suggestions=[],
        meal_tweaks=[],
    )
