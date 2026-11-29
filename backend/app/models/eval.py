from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func

from app.database import Base

# Eval tables (DECISIONS.md D8). These are developer tooling, not user data,
# so unlike every other table they have no user_id column.


class EvalConfig(Base):
    """One distinct setup the agent was evaluated under.

    The primary key is a hash of the parts below, so two runs share a config
    only when every part matches and nobody has to bump a version by hand.
    The git commit is NOT part of the identity (it lives on the run), because
    most commits don't change behavior.
    """

    __tablename__ = "eval_configs"

    config_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(100), nullable=False)
    # Everything sent to the API call except the messages (max_tokens, etc.).
    settings: Mapped[dict] = mapped_column(JSONB, nullable=False)
    prompt_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    tools_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    world_version: Mapped[str] = mapped_column(String(64), nullable=False)
    judge_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class EvalRun(Base):
    """One recorded run of one case under one config, plus the judge's verdict."""

    __tablename__ = "eval_runs"
    __table_args__ = (
        # repeat is numbered within a batch and case.
        UniqueConstraint("batch_id", "case_id", "repeat", name="uq_eval_runs_batch_case_repeat"),
        Index("ix_eval_runs_config_case", "config_id", "case_id"),
    )

    run_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    case_id: Mapped[str] = mapped_column(String(100), nullable=False)
    config_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("eval_configs.config_id"), nullable=False
    )
    repeat: Mapped[int] = mapped_column(Integer, nullable=False)
    # Informational only; not part of the config identity.
    git_commit: Mapped[str | None] = mapped_column(String(40))
    # True when the working tree had uncommitted changes at run start, so
    # git_commit does not describe the code that ran. None = unknown.
    git_dirty: Mapped[bool | None] = mapped_column(Boolean)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # From the loop. The full transcript lets old runs be re-judged without
    # calling the model again.
    transcript: Mapped[list | None] = mapped_column(JSONB)
    final_text: Mapped[str | None] = mapped_column(Text)
    cards: Mapped[list | None] = mapped_column(JSONB)
    error: Mapped[str | None] = mapped_column(Text)
    steps: Mapped[int | None] = mapped_column(Integer)
    tool_calls: Mapped[int | None] = mapped_column(Integer)
    input_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)
    cache_read_tokens: Mapped[int | None] = mapped_column(Integer)
    cache_creation_tokens: Mapped[int | None] = mapped_column(Integer)
    latency_ms: Mapped[int | None] = mapped_column(Integer)

    # From the judge. Null until judged. A run with an infra error is not a
    # model failure: it is judged `passed = null` and reported separately.
    passed: Mapped[bool | None] = mapped_column(Boolean)
    failed_checks: Mapped[list | None] = mapped_column(JSONB)
    failure_severity: Mapped[str | None] = mapped_column(String(20))
