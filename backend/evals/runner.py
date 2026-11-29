"""Sequential eval runner (Track 1b, Step A).

For each case, N repeats: build a fresh conversation, run the real agent
loop against the frozen world, record everything, judge it, store the row.
"""
import uuid
from datetime import datetime, timezone
from statistics import mean
from types import SimpleNamespace
from unittest.mock import patch

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agent.loop import run_agent_turn
from app.agent.prompt import build_system_prompt
from app.agent.tools import ToolContext
from app.models import EvalConfig, EvalRun
from evals.cases import Case
from evals.fingerprint import PINNED_DATE, EvalSetup, build_setup
from evals.judge import RunRecord, judge, judge_hash
from evals.world import WORLD_VERSION, FrozenProvider, seed_world


def current_setup(model: str) -> EvalSetup:
    return build_setup(model=model, world_version=WORLD_VERSION, judge_hash=judge_hash())


async def ensure_config(db: AsyncSession, setup: EvalSetup) -> str:
    config_id = setup.config_id
    if await db.get(EvalConfig, config_id) is None:
        db.add(
            EvalConfig(
                config_id=config_id,
                model=setup.model,
                settings=setup.settings,
                prompt_hash=setup.prompt_hash,
                tools_hash=setup.tools_hash,
                code_hash=setup.code_hash,
                world_version=setup.world_version,
                judge_hash=setup.judge_hash,
            )
        )
        await db.commit()
    return config_id


async def run_one(
    case: Case,
    *,
    client,
    setup: EvalSetup,
    session_factory: async_sessionmaker,
    batch_id: str,
    repeat: int,
    git_commit: str | None = None,
    git_dirty: bool | None = None,
) -> EvalRun:
    provider = FrozenProvider(case.provider_mode)
    messages: list[dict] = []
    started = datetime.now(timezone.utc)
    row = EvalRun(
        run_id=str(uuid.uuid4()),
        batch_id=batch_id,
        case_id=case.id,
        config_id=setup.config_id,
        repeat=repeat,
        git_commit=git_commit,
        git_dirty=git_dirty,
        started_at=started,
    )
    async with session_factory() as db:
        try:
            with patch(
                "app.services.food_service.get_food_search_provider", lambda: provider
            ):
                ctx = ToolContext(db=db, conversation_id=str(uuid.uuid4()))
                response = await run_agent_turn(
                    client=client,
                    model=setup.model,
                    ctx=ctx,
                    messages=messages,
                    user_text=case.user_text,
                    system_prompt=build_system_prompt(PINNED_DATE),
                )
        except Exception as exc:  # API outage, bug in the harness: not a model failure
            row.error = f"infra: {type(exc).__name__}: {exc}"
            row.transcript = messages
        else:
            usage = response.usage
            row.transcript = messages
            row.final_text = response.text
            row.cards = [b.model_dump() for b in response.blocks]
            row.error = response.error
            row.steps = usage.steps
            row.tool_calls = usage.tool_calls
            row.input_tokens = usage.input_tokens
            row.output_tokens = usage.output_tokens
            row.cache_read_tokens = usage.cache_read_tokens
            row.cache_creation_tokens = usage.cache_creation_tokens
            row.latency_ms = round(usage.latency_ms)
            verdict = judge(
                RunRecord(messages, response.text, row.cards, response.error), case.checks
            )
            row.passed = verdict.passed
            row.failed_checks = verdict.failed_checks
            severity = verdict.severity
            row.failure_severity = severity
        row.finished_at = datetime.now(timezone.utc)
        db.add(row)
        await db.commit()
    return row


async def run_batch(
    cases: list[Case],
    *,
    client,
    model: str,
    session_factory: async_sessionmaker,
    repeats: int,
    git_commit: str | None = None,
    git_dirty: bool | None = None,
) -> str:
    batch_id = str(uuid.uuid4())
    setup = current_setup(model)
    async with session_factory() as db:
        await seed_world(db)
        await ensure_config(db, setup)
    for case in cases:
        for repeat in range(1, repeats + 1):
            await run_one(
                case,
                client=client,
                setup=setup,
                session_factory=session_factory,
                batch_id=batch_id,
                repeat=repeat,
                git_commit=git_commit,
                git_dirty=git_dirty,
            )
    return batch_id


# ----------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------
async def load_runs(db: AsyncSession, batch_id: str) -> list[EvalRun]:
    result = await db.scalars(
        select(EvalRun).where(EvalRun.batch_id == batch_id).order_by(EvalRun.case_id, EvalRun.repeat)
    )
    return list(result)


def summarize(runs: list[EvalRun], cases: list[Case]) -> list[dict]:
    """Per case, never one average: counts, gate verdict, cost and latency.
    Infra errors are reported separately and excluded from the pass count."""
    by_case = {c.id: c for c in cases}
    rows = []
    for case_id in sorted({r.case_id for r in runs}):
        case_runs = [r for r in runs if r.case_id == case_id]
        judged = [r for r in case_runs if r.passed is not None]
        passed = sum(1 for r in judged if r.passed)
        failed = len(judged) - passed
        gate = by_case[case_id].gate
        if not judged:
            status = "NO DATA"
        elif "max_failures" in gate:
            status = "PASS" if failed <= gate["max_failures"] else "FAIL"
        else:
            status = "PASS" if passed / len(judged) >= gate["min_pass_rate"] else "FAIL"
        measured = [r for r in judged if r.steps is not None]
        rows.append(
            {
                "case": case_id,
                "runs": len(case_runs),
                "passed": passed,
                "failed": failed,
                "infra_errors": len(case_runs) - len(judged),
                "gate": status,
                "avg_steps": round(mean(r.steps for r in measured), 1) if measured else None,
                "avg_in_tokens": round(mean(r.input_tokens for r in measured)) if measured else None,
                "avg_latency_ms": round(mean(r.latency_ms for r in measured)) if measured else None,
                "top_failure": _top_failure(judged),
            }
        )
    return rows


def _top_failure(judged: list[EvalRun]) -> str | None:
    counts: dict[str, int] = {}
    for r in judged:
        for f in r.failed_checks or []:
            counts[f["check"]] = counts.get(f["check"], 0) + 1
    return max(counts, key=counts.get) if counts else None


def format_table(rows: list[dict]) -> str:
    header = f"{'case':28} {'pass':>8} {'infra':>5} {'gate':>8} {'steps':>6} {'in_tok':>7} {'ms':>7}  top failure"
    lines = [header, "-" * len(header)]
    for r in rows:
        judged = r["passed"] + r["failed"]
        lines.append(
            f"{r['case']:28} {r['passed']:>3}/{judged:<4} {r['infra_errors']:>5} {r['gate']:>8} "
            f"{str(r['avg_steps']):>6} {str(r['avg_in_tokens']):>7} {str(r['avg_latency_ms']):>7}  "
            f"{r['top_failure'] or ''}"
        )
    return "\n".join(lines)


def rejudge(runs: list, cases: list[Case]) -> list:
    """Score stored runs again with the current checks, without calling the
    model. Read-only: nothing is written back. Infra-error runs stay unjudged."""
    by_case = {c.id: c for c in cases}
    out = []
    for r in runs:
        if r.passed is None:
            out.append(r)
            continue
        verdict = judge(
            RunRecord(r.transcript or [], r.final_text or "", r.cards or [], r.error),
            by_case[r.case_id].checks,
        )
        out.append(
            SimpleNamespace(
                case_id=r.case_id,
                passed=verdict.passed,
                steps=r.steps,
                input_tokens=r.input_tokens,
                latency_ms=r.latency_ms,
                failed_checks=verdict.failed_checks,
            )
        )
    return out


def compare(rows_a: list[dict], rows_b: list[dict]) -> str:
    """Per-case side-by-side of two batches (before and after a change)."""
    a = {r["case"]: r for r in rows_a}
    b = {r["case"]: r for r in rows_b}
    header = f"{'case':28} {'before':>9} {'after':>9} {'change':>7}  gate"
    lines = [header, "-" * len(header)]
    for case in sorted(set(a) | set(b)):
        ra, rb = a.get(case), b.get(case)
        before = f"{ra['passed']}/{ra['passed'] + ra['failed']}" if ra else "-"
        after = f"{rb['passed']}/{rb['passed'] + rb['failed']}" if rb else "-"
        change = ""
        if ra and rb and (ra["passed"] + ra["failed"]) == (rb["passed"] + rb["failed"]):
            delta = rb["passed"] - ra["passed"]
            change = f"{delta:+d}" if delta else "0"
        gate = f"{ra['gate'] if ra else '-'} -> {rb['gate'] if rb else '-'}"
        lines.append(f"{case:28} {before:>9} {after:>9} {change:>7}  {gate}")
    return "\n".join(lines)
