"""LLM-as-judge scoring for suggest-meals eval cases.

Schema-validity and constraint-respect are checked deterministically in
the runner (they have unambiguous pass/fail criteria). The judge only
handles the qualitative dimensions where a model's judgement is useful.
"""
from __future__ import annotations

import json
import logging

from anthropic import APIError, AsyncAnthropic
from pydantic import BaseModel, Field

from app.config import settings
from app.schemas.nutrient_gaps import (
    NutrientFlags,
    ProfileSummary,
    SuggestMealsResult,
)
from eval.fixtures import EvalCase

logger = logging.getLogger(__name__)

_JUDGE_MAX_TOKENS = 1024


class RubricScores(BaseModel):
    """Per-dimension scores from the LLM-as-judge."""
    addresses_correctness: int = Field(ge=1, le=5)
    groundedness: int = Field(ge=1, le=5)
    specificity: int = Field(ge=1, le=5)
    macro_plausibility: int = Field(ge=1, le=5)
    notes: str = ""


JUDGE_SYSTEM_PROMPT = """\
You are evaluating a nutrition AI's meal suggestions against a rubric. \
You will receive a user's profile, their flagged nutrient deficiencies \
and exceedances, their meal history, a list of nutrient keys the \
response was expected to address, and the AI's response.

Score the AI on four dimensions (1-5 each, where 5 is excellent and 1 \
is poor). Use the full range — do not default to 3.

1. ADDRESSES_CORRECTNESS — Are the expected nutrient keys present in \
the response's addresses[] fields?
   - 5: every expected key appears in at least one addresses[]
   - 3: most are addressed but one or two missing
   - 1: most or all expected keys are missing

2. GROUNDEDNESS — Are the tweaks anchored in meals that actually appear \
in the history? Are new meals composed of common, plausible foods?
   - 5: every meal_tweaks group references a meal that's in the history; \
new meals use realistic ingredients
   - 3: mostly grounded with some generic suggestions
   - 1: tweaks reference meals not in the history, or new meals are \
exotic / supplement-driven

3. SPECIFICITY — Are suggestions concrete enough to act on?
   - 5: amounts and named ingredients ("Add 1 tbsp chia seeds")
   - 3: actionable but some vague phrasing
   - 1: mostly vague advice ("eat more iron-rich foods")

4. MACRO_PLAUSIBILITY — When estimated_macros is provided on new meal \
suggestions, are the values reasonable for the listed ingredients?
   - 5: macros are consistent with the ingredients
   - 3: mostly plausible, some off
   - 1: macros are wildly off
   - If no macros are provided at all, score 3 (neutral).

Respond ONLY with JSON — no prose, no markdown fences, no preamble:

{
  "addresses_correctness": <1-5>,
  "groundedness": <1-5>,
  "specificity": <1-5>,
  "macro_plausibility": <1-5>,
  "notes": "<2-3 sentence overall assessment>"
}
"""


JUDGE_USER_TEMPLATE = """\
USER PROFILE
{profile_json}

NUTRIENT FLAGS
{flags_json}

MEAL HISTORY (first {history_cap} entries shown)
{meal_history_json}

EXPECTED ADDRESSES
{expected_addresses}

AI RESPONSE
{response_json}

Score now.
"""


async def score_case(
    client: AsyncAnthropic,
    case: EvalCase,
    response: SuggestMealsResult,
    history_cap: int = 10,
) -> RubricScores | None:
    """Score one AI response against its fixture. Returns None on hard
    failure so the runner can flag the case for manual review rather
    than fudging a score."""
    capped_history = case.meal_history.model_copy(
        update={"entries": case.meal_history.entries[:history_cap]}
    )
    user_message = JUDGE_USER_TEMPLATE.format(
        profile_json=case.profile.model_dump_json(indent=2, exclude_none=True),
        flags_json=case.flags.model_dump_json(indent=2),
        meal_history_json=capped_history.model_dump_json(indent=2),
        expected_addresses=", ".join(case.expected_addresses) or "(none)",
        response_json=response.model_dump_json(indent=2),
        history_cap=history_cap,
    )

    try:
        api_response = await client.messages.create(
            model=settings.claude_model,
            max_tokens=_JUDGE_MAX_TOKENS,
            system=[{"type": "text", "text": JUDGE_SYSTEM_PROMPT,
                     "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": user_message}],
        )
    except APIError as e:
        logger.exception("Judge API error for case %s: %s", case.name, e)
        return None

    text = "".join(
        b.text for b in api_response.content if getattr(b, "type", None) == "text"
    ).strip()
    payload = _extract_json(text)
    if payload is None:
        logger.warning("Judge returned non-JSON for case %s: %r", case.name, text[:300])
        return None
    try:
        return RubricScores.model_validate(payload)
    except Exception as e:
        logger.warning("Judge schema mismatch for case %s: %s; payload=%r",
                       case.name, e, payload)
        return None


def _extract_json(text: str) -> dict | None:
    """Same tolerant extractor as the suggest-meals path."""
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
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
    first = text.find("{")
    last = text.rfind("}")
    if first != -1 and last > first:
        try:
            return json.loads(text[first:last + 1])
        except json.JSONDecodeError:
            pass
    return None
