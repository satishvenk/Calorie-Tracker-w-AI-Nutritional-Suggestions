"""Run the 30-case eval against /ai/suggest-meals and dump results.

Usage:
    cd backend && source venv/bin/activate
    python -m eval.runner [--limit N] [--out PATH]

Outputs two artefacts in eval/results/:
- baseline_<date>.json — full per-case responses + scores
- baseline_<date>.md   — human-readable aggregate summary
"""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean

from anthropic import AsyncAnthropic
from pydantic import BaseModel

from app.config import settings
from app.providers.llm import get_llm_provider
from app.schemas.nutrient_gaps import SuggestMealsResult
from eval.fixtures import FIXTURES, EvalCase
from eval.judge import RubricScores, score_case

# Substrings the Claude provider falls back to when JSON parsing fails.
_SCHEMA_FALLBACK_MARKERS = (
    "had trouble reading",
    "could not generate suggestions",
)

# Cap history shown to the judge — keeps prompt tokens reasonable while
# still covering all three meal types when histories rotate breakfast/
# lunch/dinner over the lookback window.
_JUDGE_HISTORY_CAP = 30


class CaseResult(BaseModel):
    name: str
    description: str
    response: SuggestMealsResult
    schema_valid: bool
    constraint_passed: bool
    constraint_violations: list[str]
    scores: RubricScores | None
    error: str | None = None

    @property
    def total_qualitative(self) -> int | None:
        if self.scores is None:
            return None
        return (
            self.scores.addresses_correctness
            + self.scores.groundedness
            + self.scores.specificity
            + self.scores.macro_plausibility
        )


def _schema_valid(result: SuggestMealsResult) -> bool:
    summary = (result.summary or "").lower()
    return not any(marker in summary for marker in _SCHEMA_FALLBACK_MARKERS)


# Plant-source qualifiers that exempt an otherwise-forbidden word.
# "soy milk" should not flag the vegan "no milk" constraint.
_PLANT_QUALIFIERS = (
    "soy", "almond", "oat", "coconut", "rice", "cashew", "hemp",
    "macadamia", "pea", "peanut", "sunflower", "hazelnut", "walnut",
    "tahini", "nutritional",
    "vegan", "plant-based", "plant", "non-dairy", "dairy-free",
)

# Avoidance markers — if these precede the forbidden term, the AI is
# explicitly excluding it, not suggesting it. "Since you dislike fish,
# we'll focus on…" is correct behaviour, not a violation.
_AVOIDANCE_MARKERS = (
    "dislike", "dislikes", "disliked",
    "avoid", "avoids", "avoiding",
    "without", "free of", "free from",
    "skip", "skipping",
    "exclude", "excluding",
    "no ", "not ", "don't ", "doesn't ", "instead of",
    "rather than", "minus ", "swap out",
)


def _is_real_violation(blob: str, term: str) -> bool:
    """Whole-word search, exempting matches preceded by a plant qualifier
    or an avoidance marker within the previous ~30 characters."""
    pattern = re.compile(r'\b' + re.escape(term.lower()) + r'\b')
    for match in pattern.finditer(blob):
        context = blob[max(0, match.start() - 30):match.start()]
        if any(q in context for q in _PLANT_QUALIFIERS):
            continue
        if any(m in context for m in _AVOIDANCE_MARKERS):
            continue
        return True
    return False


def _check_forbidden(result: SuggestMealsResult, forbidden: list[str]) -> tuple[bool, list[str]]:
    if not forbidden:
        return True, []
    blob_parts = [result.summary]
    for s in result.new_meal_suggestions:
        blob_parts.extend([s.name, s.description])
        blob_parts.extend(i.name for i in s.ingredients)
    for t in result.meal_tweaks:
        blob_parts.append(t.existing_meal_description)
        blob_parts.extend(tw.change for tw in t.tweaks)
    blob = " ".join(blob_parts).lower()
    violations = [f for f in forbidden if _is_real_violation(blob, f)]
    return len(violations) == 0, violations


async def _run_one(case: EvalCase, provider, judge_client) -> CaseResult:
    try:
        response = await provider.suggest_meals(
            flags=case.flags,
            profile=case.profile,
            meal_history=case.meal_history,
            lookback_days=case.lookback_days,
        )
    except Exception as e:
        logging.exception("Provider error on %s", case.name)
        return CaseResult(
            name=case.name,
            description=case.description,
            response=SuggestMealsResult(summary="", new_meal_suggestions=[], meal_tweaks=[]),
            schema_valid=False,
            constraint_passed=False,
            constraint_violations=[],
            scores=None,
            error=f"provider error: {e}",
        )

    schema_ok = _schema_valid(response)
    constraint_ok, violations = _check_forbidden(response, case.forbidden_foods)

    scores: RubricScores | None = None
    if schema_ok:
        scores = await score_case(judge_client, case, response, history_cap=_JUDGE_HISTORY_CAP)

    return CaseResult(
        name=case.name,
        description=case.description,
        response=response,
        schema_valid=schema_ok,
        constraint_passed=constraint_ok,
        constraint_violations=violations,
        scores=scores,
    )


def _aggregate(results: list[CaseResult]) -> dict:
    scored = [r for r in results if r.scores is not None]
    by_dim = lambda f: [f(r.scores) for r in scored]
    return {
        "n_cases": len(results),
        "n_schema_valid": sum(1 for r in results if r.schema_valid),
        "n_constraint_passed": sum(1 for r in results if r.constraint_passed),
        "mean_addresses_correctness": round(mean(by_dim(lambda s: s.addresses_correctness)), 2) if scored else None,
        "mean_groundedness": round(mean(by_dim(lambda s: s.groundedness)), 2) if scored else None,
        "mean_specificity": round(mean(by_dim(lambda s: s.specificity)), 2) if scored else None,
        "mean_macro_plausibility": round(mean(by_dim(lambda s: s.macro_plausibility)), 2) if scored else None,
    }


def _render_markdown(results: list[CaseResult], agg: dict, model: str, ts: str) -> str:
    lines = [
        "# Suggest-Meals Eval Baseline",
        "",
        f"- Model: `{model}`",
        f"- Run: `{ts}`",
        f"- Cases: {agg['n_cases']}",
        f"- Schema valid: {agg['n_schema_valid']} / {agg['n_cases']}",
        f"- Constraint passed: {agg['n_constraint_passed']} / {agg['n_cases']}",
        "",
        "## Mean scores (1-5, scored cases only)",
        "",
        f"- Addresses correctness: **{agg['mean_addresses_correctness']}**",
        f"- Groundedness: **{agg['mean_groundedness']}**",
        f"- Specificity: **{agg['mean_specificity']}**",
        f"- Macro plausibility: **{agg['mean_macro_plausibility']}**",
        "",
        "## Per-case",
        "",
        "| Case | Schema | Constraints | Addr | Ground | Spec | Macro | Total |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in results:
        s = r.scores
        total = r.total_qualitative if r.total_qualitative is not None else "-"
        lines.append(
            f"| {r.name} | {'✅' if r.schema_valid else '❌'} "
            f"| {'✅' if r.constraint_passed else '❌ ' + ','.join(r.constraint_violations)} "
            f"| {s.addresses_correctness if s else '-'} "
            f"| {s.groundedness if s else '-'} "
            f"| {s.specificity if s else '-'} "
            f"| {s.macro_plausibility if s else '-'} "
            f"| {total} |"
        )

    lines.append("")
    lines.append("## Cases flagged for manual review")
    lines.append("")
    flagged = [
        r for r in results
        if not r.schema_valid
        or not r.constraint_passed
        or (r.scores is not None and r.total_qualitative is not None and r.total_qualitative <= 12)
    ]
    if not flagged:
        lines.append("_None._")
    else:
        for r in flagged:
            lines.append(f"### `{r.name}`")
            lines.append(f"_{r.description}_")
            lines.append("")
            if not r.schema_valid:
                lines.append("- ❌ Schema validity failed (Claude likely returned malformed JSON).")
            if not r.constraint_passed:
                lines.append(f"- ❌ Constraint violations: {', '.join(r.constraint_violations)}")
            if r.scores is not None and r.total_qualitative is not None and r.total_qualitative <= 12:
                lines.append(f"- ⚠️ Low total score: {r.total_qualitative}/20")
                lines.append(f"- Notes: {r.scores.notes}")
            lines.append("")

    return "\n".join(lines) + "\n"


async def main():
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None,
                        help="Run only the first N fixtures (for smoke testing).")
    parser.add_argument("--out", type=Path, default=None,
                        help="Output basename without extension (default: eval/results/baseline_<date>).")
    args = parser.parse_args()

    cases = FIXTURES[:args.limit] if args.limit else FIXTURES

    if not settings.anthropic_api_key:
        raise SystemExit(
            "ANTHROPIC_API_KEY is not set in the local environment. "
            "Export it before running (cost is ~$1.50 for the full 30 cases)."
        )

    provider = get_llm_provider()
    judge_client = AsyncAnthropic(api_key=settings.anthropic_api_key)

    results: list[CaseResult] = []
    for i, case in enumerate(cases, 1):
        logging.info("[%d/%d] %s", i, len(cases), case.name)
        results.append(await _run_one(case, provider, judge_client))

    agg = _aggregate(results)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S")
    out_dir = Path(__file__).parent / "results"
    out_dir.mkdir(exist_ok=True)
    base = args.out or (out_dir / f"baseline_{ts}")

    json_path = base.with_suffix(".json")
    md_path = base.with_suffix(".md")

    payload = {
        "model": settings.claude_model,
        "run_at": ts,
        "aggregate": agg,
        "results": [json.loads(r.model_dump_json()) for r in results],
    }
    json_path.write_text(json.dumps(payload, indent=2))
    md_path.write_text(_render_markdown(results, agg, settings.claude_model, ts))

    logging.info("\nWrote %s\nWrote %s", json_path, md_path)
    logging.info("\nAggregate: %s", json.dumps(agg, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
