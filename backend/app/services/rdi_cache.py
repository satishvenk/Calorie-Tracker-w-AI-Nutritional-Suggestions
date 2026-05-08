"""In-memory RDI lookup table.

The age_bracket and rdi tables are static reference data. Loading them
once on app startup avoids hitting the DB on every nutrient analysis.

`prefer_not_to_say` is intentionally not seeded — it is computed here
as the conservative lower bound of male/female values, per the spec.
"""
from decimal import Decimal
from typing import NamedTuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import RDI, AgeBracket


class RDIValue(NamedTuple):
    recommended_value: Decimal
    unit: str
    upper_limit: Decimal | None


# (min_age, max_age, bracket_id), sorted by min_age ascending.
_BRACKETS: list[tuple[int, int, int]] = []
# (bracket_id, sex, nutrient) -> RDIValue. sex ∈ {male, female} only —
# prefer_not_to_say is derived in lookup().
_RDI: dict[tuple[int, str, str], RDIValue] = {}


async def warm_cache(db: AsyncSession) -> None:
    """Populate the module-level cache from the DB. Idempotent."""
    bracket_rows = (await db.execute(select(AgeBracket))).scalars().all()
    rdi_rows = (await db.execute(select(RDI))).scalars().all()

    _BRACKETS.clear()
    _BRACKETS.extend(
        sorted(
            ((b.min_age, b.max_age, b.id) for b in bracket_rows),
            key=lambda t: t[0],
        )
    )

    _RDI.clear()
    for r in rdi_rows:
        _RDI[(r.bracket_id, r.biological_sex_for_recommendations, r.nutrient)] = RDIValue(
            recommended_value=r.recommended_value,
            unit=r.unit,
            upper_limit=r.upper_limit,
        )


def bracket_for_age(age: int) -> int | None:
    for min_age, max_age, bracket_id in _BRACKETS:
        if min_age <= age <= max_age:
            return bracket_id
    return None


def lookup(bracket_id: int, sex: str, nutrient: str) -> RDIValue | None:
    """Look up the RDI for (bracket, sex, nutrient).

    For `prefer_not_to_say`, returns the conservative lower bound of
    male and female: lower recommended_value as the target, lower
    upper_limit as the ceiling. The conservative choice protects
    against toxicity for nutrients like Vitamin D that have ULs.
    """
    if sex in ("male", "female"):
        return _RDI.get((bracket_id, sex, nutrient))

    if sex == "prefer_not_to_say":
        male = _RDI.get((bracket_id, "male", nutrient))
        female = _RDI.get((bracket_id, "female", nutrient))
        if male is None and female is None:
            return None
        candidates = [v for v in (male, female) if v is not None]
        recommended = min(c.recommended_value for c in candidates)
        unit = candidates[0].unit
        ul_values = [c.upper_limit for c in candidates if c.upper_limit is not None]
        upper_limit = min(ul_values) if ul_values else None
        return RDIValue(
            recommended_value=recommended,
            unit=unit,
            upper_limit=upper_limit,
        )

    return None
