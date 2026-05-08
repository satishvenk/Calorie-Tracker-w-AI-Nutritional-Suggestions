"""phase4 RDI tables: age_bracket, rdi, completion fields

Revision ID: 590633c2889a
Revises: 1114609988e7
Create Date: 2026-05-08 13:19:59.565611

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '590633c2889a'
down_revision: Union[str, None] = '1114609988e7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('age_bracket',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('min_age', sa.Integer(), nullable=False),
    sa.Column('max_age', sa.Integer(), nullable=False),
    sa.CheckConstraint('max_age > min_age', name='ck_age_bracket_range'),
    sa.CheckConstraint('min_age >= 19', name='ck_age_bracket_min_adult'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('rdi',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('bracket_id', sa.Integer(), nullable=False),
    sa.Column('biological_sex_for_recommendations', sa.String(length=20), nullable=False),
    sa.Column('nutrient', sa.String(length=50), nullable=False),
    sa.Column('recommended_value', sa.Numeric(precision=10, scale=2), nullable=False),
    sa.Column('unit', sa.String(length=10), nullable=False),
    sa.Column('upper_limit', sa.Numeric(precision=10, scale=2), nullable=True),
    sa.CheckConstraint("biological_sex_for_recommendations IN ('male', 'female', 'prefer_not_to_say')", name='ck_rdi_bio_sex'),
    sa.ForeignKeyConstraint(['bracket_id'], ['age_bracket.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('bracket_id', 'biological_sex_for_recommendations', 'nutrient', name='uq_rdi_bracket_sex_nutrient')
    )
    op.create_index(op.f('ix_rdi_bracket_id'), 'rdi', ['bracket_id'], unique=False)
    op.add_column('daily_log_entries', sa.Column('completed', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('daily_log_entries', sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True))
    op.add_column('user_profiles', sa.Column('age', sa.Integer(), nullable=True))
    op.add_column('user_profiles', sa.Column('biological_sex_for_recommendations', sa.String(length=20), nullable=True))
    op.create_check_constraint(
        'ck_user_profile_age_adult',
        'user_profiles',
        'age IS NULL OR age >= 19',
    )
    op.create_check_constraint(
        'ck_user_profile_bio_sex',
        'user_profiles',
        "biological_sex_for_recommendations IS NULL "
        "OR biological_sex_for_recommendations IN ('male', 'female', 'prefer_not_to_say')",
    )

    # Seed NIH adult age brackets (https://ods.od.nih.gov reference tables).
    op.bulk_insert(
        sa.table(
            'age_bracket',
            sa.column('id', sa.Integer),
            sa.column('min_age', sa.Integer),
            sa.column('max_age', sa.Integer),
        ),
        [
            {'id': 1, 'min_age': 19, 'max_age': 30},
            {'id': 2, 'min_age': 31, 'max_age': 50},
            {'id': 3, 'min_age': 51, 'max_age': 70},
            {'id': 4, 'min_age': 71, 'max_age': 999},
        ],
    )

    # Seed NIH RDA / Tolerable Upper Intake Levels for adults.
    # Source: https://ods.od.nih.gov reference tables.
    # prefer_not_to_say is intentionally not seeded — the service layer
    # derives it from min(male, female) values per the spec.
    # Magnesium has no UL here: NIH's 350mg UL applies to supplemental
    # intake only, which conflicts with the food-derived RDA values
    # tracked here.
    rdi_table = sa.table(
        'rdi',
        sa.column('bracket_id', sa.Integer),
        sa.column('biological_sex_for_recommendations', sa.String),
        sa.column('nutrient', sa.String),
        sa.column('recommended_value', sa.Numeric),
        sa.column('unit', sa.String),
        sa.column('upper_limit', sa.Numeric),
    )

    # (nutrient, unit, ul_by_bracket, male_rda_by_bracket, female_rda_by_bracket)
    # ul_by_bracket: tuple of 4 values (one per bracket); None means no UL.
    seed_data = [
        ('iron', 'mg',
         (45, 45, 45, 45),
         (8, 8, 8, 8),
         (18, 18, 8, 8)),
        ('calcium', 'mg',
         (2500, 2500, 2000, 2000),
         (1000, 1000, 1000, 1200),
         (1000, 1000, 1200, 1200)),
        ('magnesium', 'mg',
         (None, None, None, None),
         (400, 420, 420, 420),
         (310, 320, 320, 320)),
        ('potassium', 'mg',
         (None, None, None, None),
         (3400, 3400, 3400, 3400),
         (2600, 2600, 2600, 2600)),
        ('vitamin_c', 'mg',
         (2000, 2000, 2000, 2000),
         (90, 90, 90, 90),
         (75, 75, 75, 75)),
        ('vitamin_d', 'mcg',
         (100, 100, 100, 100),
         (15, 15, 15, 20),
         (15, 15, 15, 20)),
        ('vitamin_b12', 'mcg',
         (None, None, None, None),
         (2.4, 2.4, 2.4, 2.4),
         (2.4, 2.4, 2.4, 2.4)),
        ('folate', 'mcg',
         (1000, 1000, 1000, 1000),
         (400, 400, 400, 400),
         (400, 400, 400, 400)),
    ]

    rows = []
    for nutrient, unit, uls, male_rdas, female_rdas in seed_data:
        for bracket_id in (1, 2, 3, 4):
            idx = bracket_id - 1
            rows.append({
                'bracket_id': bracket_id,
                'biological_sex_for_recommendations': 'male',
                'nutrient': nutrient,
                'recommended_value': male_rdas[idx],
                'unit': unit,
                'upper_limit': uls[idx],
            })
            rows.append({
                'bracket_id': bracket_id,
                'biological_sex_for_recommendations': 'female',
                'nutrient': nutrient,
                'recommended_value': female_rdas[idx],
                'unit': unit,
                'upper_limit': uls[idx],
            })

    op.bulk_insert(rdi_table, rows)


def downgrade() -> None:
    op.drop_constraint('ck_user_profile_bio_sex', 'user_profiles', type_='check')
    op.drop_constraint('ck_user_profile_age_adult', 'user_profiles', type_='check')
    op.drop_column('user_profiles', 'biological_sex_for_recommendations')
    op.drop_column('user_profiles', 'age')
    op.drop_column('daily_log_entries', 'completed_at')
    op.drop_column('daily_log_entries', 'completed')
    op.drop_index(op.f('ix_rdi_bracket_id'), table_name='rdi')
    op.drop_table('rdi')
    op.drop_table('age_bracket')
