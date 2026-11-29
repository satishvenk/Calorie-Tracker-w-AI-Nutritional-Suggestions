"""eval_runs: git_dirty flag

Revision ID: f3b8c1d27a55
Revises: ea2701946059
Create Date: 2026-11-28
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "f3b8c1d27a55"
down_revision: Union[str, None] = "ea2701946059"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("eval_runs", sa.Column("git_dirty", sa.Boolean(), nullable=True))


def downgrade() -> None:
    op.drop_column("eval_runs", "git_dirty")
