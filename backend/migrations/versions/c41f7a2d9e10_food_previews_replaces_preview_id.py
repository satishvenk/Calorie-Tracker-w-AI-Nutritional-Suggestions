"""food_previews replaces_preview_id

Revision ID: c41f7a2d9e10
Revises: 9319d9b0bf1d
Create Date: 2026-11-23 22:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c41f7a2d9e10'
down_revision: Union[str, None] = '9319d9b0bf1d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('food_previews', sa.Column('replaces_preview_id', sa.String(length=36), nullable=True))
    op.create_foreign_key(
        'fk_food_previews_replaces_preview_id',
        'food_previews', 'food_previews',
        ['replaces_preview_id'], ['id'],
        ondelete='SET NULL',
    )
    # Unique: each card has at most one successor (chains are straight lines).
    op.create_index('uq_food_previews_replaces_preview_id', 'food_previews', ['replaces_preview_id'], unique=True)


def downgrade() -> None:
    op.drop_index('uq_food_previews_replaces_preview_id', table_name='food_previews')
    op.drop_constraint('fk_food_previews_replaces_preview_id', 'food_previews', type_='foreignkey')
    op.drop_column('food_previews', 'replaces_preview_id')
