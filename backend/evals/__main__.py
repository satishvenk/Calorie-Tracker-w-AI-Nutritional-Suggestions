"""Run the evals:  python -m evals --repeats 3 [--case simple_log_grams ...]

Needs ANTHROPIC_API_KEY (via app settings) and EVAL_DATABASE_URL pointing at
a throwaway Postgres database whose name ends in `_eval`. Use 3 repeats while
iterating and 10 as the gate (DECISIONS.md D8)."""
import argparse
import asyncio
import os
import subprocess

from anthropic import AsyncAnthropic
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401
from app.config import settings
from app.database import Base
from evals.cases import load_cases
from evals.runner import compare, format_table, load_runs, rejudge, run_batch, summarize

DEFAULT_MODEL = "claude-sonnet-4-5-20250929"


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--case", action="append", help="case id (repeatable); default all")
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument(
        "--rejudge", metavar="BATCH_ID",
        help="score a stored batch again with the current checks (no model calls, nothing written)",
    )
    parser.add_argument(
        "--compare", nargs=2, metavar=("BEFORE", "AFTER"),
        help="per-case side by side of two stored batches (no model calls)",
    )
    args = parser.parse_args()

    url = os.environ.get("EVAL_DATABASE_URL", "")
    if not (make_url(url).database or "").endswith("_eval"):
        raise SystemExit("EVAL_DATABASE_URL must point at a database whose name ends in '_eval'.")

    cases = load_cases()
    if args.case:
        cases = [c for c in cases if c.id in args.case]
    if not cases:
        raise SystemExit("No matching cases.")

    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    if args.compare:
        sides = []
        async with session_factory() as db:
            for batch in args.compare:
                sides.append(summarize(await load_runs(db, batch), load_cases()))
        print(compare(*sides))
        await engine.dispose()
        return

    if args.rejudge:
        async with session_factory() as db:
            runs = await load_runs(db, args.rejudge)
        print(f"re-judged batch {args.rejudge} ({len(runs)} runs, no model calls)\n")
        print(format_table(summarize(rejudge(runs, cases), cases)))
        await engine.dispose()
        return

    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        dirty = bool(
            subprocess.check_output(["git", "status", "--porcelain"], text=True).strip()
        )
    except Exception:
        commit, dirty = None, None
    if dirty:
        print("warning: uncommitted changes; runs will be flagged git_dirty (hashes are still exact)")

    batch_id = await run_batch(
        cases,
        client=AsyncAnthropic(api_key=settings.anthropic_api_key),
        model=args.model,
        session_factory=session_factory,
        repeats=args.repeats,
        git_commit=commit,
        git_dirty=dirty,
    )
    async with session_factory() as db:
        runs = await load_runs(db, batch_id)
    print(f"batch {batch_id}  ({len(runs)} runs, {args.repeats} per case)\n")
    print(format_table(summarize(runs, cases)))
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
