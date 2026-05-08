"""Rolling-average nutrient analysis.

Pulls the last 7 user-marked-complete days, sums each tracked
micronutrient across those days' logged ingredients, divides by the
number of completed days to get a daily average, and classifies each
nutrient against NIH RDA / Tolerable Upper Intake Levels.

Output is deterministic (no AI). The classification is then handed
verbatim to the LLM in the AI endpoint — the model does not re-analyse
the numbers.
"""
from decimal import Decimal

from sqlalchemy import distinct, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import DailyLogEntry, DailyLogIngredient, UserProfile
from app.schemas.nutrient_gaps import (
    DeficiencyFlag,
    ExceedanceFlag,
    NutrientAnalysis,
    NutrientFlags,
    WithinRangeFlag,
)
from app.services import rdi_cache

# Threshold of completed days for "recommendations are now meaningful".
# Independent of the lookback window — even if the user looks back 30
# days, accuracy still requires at least 7 days of logged data.
_RECOMMENDATIONS_READY_THRESHOLD = 7

DEFAULT_LOOKBACK_DAYS = 7
MIN_LOOKBACK_DAYS = 1
MAX_LOOKBACK_DAYS = 30

# (nutrient_key, DailyLogIngredient column).
# nutrient_key matches the value seeded in the rdi.nutrient column.
_NUTRIENTS: list[tuple[str, str]] = [
    ("iron", "iron_mg"),
    ("calcium", "calcium_mg"),
    ("magnesium", "magnesium_mg"),
    ("potassium", "potassium_mg"),
    ("vitamin_c", "vitamin_c_mg"),
    ("vitamin_d", "vitamin_d_ug"),
    ("vitamin_b12", "vitamin_b12_ug"),
    ("folate", "folate_ug"),
]


def _empty_analysis(completed_days: int) -> NutrientAnalysis:
    return NutrientAnalysis(
        flags=NutrientFlags(),
        completed_days_used=completed_days,
        recommendations_ready=completed_days >= _RECOMMENDATIONS_READY_THRESHOLD,
    )


class NutrientAnalysisService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def analyze(
        self, lookback_days: int = DEFAULT_LOOKBACK_DAYS
    ) -> NutrientAnalysis:
        profile = await self._get_profile()
        if profile is None or profile.age is None:
            # No demographics → cannot look up RDIs. Surface as
            # zero-completed-days so the UI shows the cold-start
            # disclaimer; an onboarding prompt is the right fix later.
            return _empty_analysis(0)

        bracket_id = rdi_cache.bracket_for_age(profile.age)
        if bracket_id is None:
            return _empty_analysis(0)

        sex = profile.biological_sex_for_recommendations or "prefer_not_to_say"

        completed_dates = await self._get_completed_dates(lookback_days)
        if not completed_dates:
            return _empty_analysis(0)

        averages = await self._compute_averages(completed_dates)
        flags = self._classify(averages, bracket_id, sex)

        return NutrientAnalysis(
            flags=flags,
            completed_days_used=len(completed_dates),
            recommendations_ready=len(completed_dates) >= _RECOMMENDATIONS_READY_THRESHOLD,
        )

    async def _get_profile(self) -> UserProfile | None:
        result = await self.db.execute(
            select(UserProfile).where(UserProfile.user_id == self.user_id)
        )
        return result.scalar_one_or_none()

    async def _get_completed_dates(self, lookback_days: int) -> list:
        """Distinct dates with at least one completed entry, most recent
        first, capped at the lookback window."""
        result = await self.db.execute(
            select(distinct(DailyLogEntry.date))
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.completed.is_(True),
            )
            .order_by(DailyLogEntry.date.desc())
            .limit(lookback_days)
        )
        return [row[0] for row in result.all()]

    async def _compute_averages(self, completed_dates: list) -> dict[str, float]:
        """Sum each nutrient across all ingredients on the given dates,
        then divide by the number of completed days. Missing values
        contribute 0 (`coalesce`)."""
        sum_columns = [
            func.coalesce(
                func.sum(getattr(DailyLogIngredient, column)), 0
            ).label(nutrient)
            for nutrient, column in _NUTRIENTS
        ]
        result = await self.db.execute(
            select(*sum_columns)
            .join(DailyLogEntry, DailyLogIngredient.log_entry_id == DailyLogEntry.id)
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date.in_(completed_dates),
            )
        )
        row = result.one()
        days = Decimal(len(completed_dates))
        averages: dict[str, float] = {}
        for nutrient, _ in _NUTRIENTS:
            total = getattr(row, nutrient) or Decimal(0)
            averages[nutrient] = float(Decimal(total) / days)
        return averages

    def _classify(
        self, averages: dict[str, float], bracket_id: int, sex: str
    ) -> NutrientFlags:
        deficiencies: list[DeficiencyFlag] = []
        exceedances: list[ExceedanceFlag] = []
        within_range: list[WithinRangeFlag] = []

        for nutrient, _ in _NUTRIENTS:
            rdi = rdi_cache.lookup(bracket_id, sex, nutrient)
            if rdi is None:
                continue
            avg = averages.get(nutrient, 0.0)
            rda = float(rdi.recommended_value)

            if avg < rda:
                deficiencies.append(
                    DeficiencyFlag(
                        nutrient=nutrient,
                        average_intake=round(avg, 2),
                        rda=rda,
                        unit=rdi.unit,
                        percent_of_rda=round((avg / rda) * 100, 1) if rda else 0.0,
                    )
                )
                continue

            if rdi.upper_limit is not None:
                ul = float(rdi.upper_limit)
                if avg > ul:
                    exceedances.append(
                        ExceedanceFlag(
                            nutrient=nutrient,
                            average_intake=round(avg, 2),
                            upper_limit=ul,
                            unit=rdi.unit,
                            percent_of_ul=round((avg / ul) * 100, 1) if ul else 0.0,
                        )
                    )
                    continue

            within_range.append(
                WithinRangeFlag(
                    nutrient=nutrient,
                    average_intake=round(avg, 2),
                    rda=rda,
                    unit=rdi.unit,
                    percent_of_rda=round((avg / rda) * 100, 1) if rda else 0.0,
                )
            )

        return NutrientFlags(
            deficiencies=deficiencies,
            exceedances=exceedances,
            within_range=within_range,
        )
