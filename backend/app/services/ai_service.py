"""Orchestration for AI endpoints.

Pulls the deterministic flags from NutrientAnalysisService, fetches
profile and (for suggest-meals) recent meal history, hands them to the
configured LLM provider, and wraps the response with cold-start
metadata so the iOS UI can show / hide the disclaimer.
"""
from datetime import date as date_type
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.models import DailyLogEntry, DailyLogIngredient, UserProfile
from app.providers.llm import get_llm_provider
from app.schemas.nutrient_gaps import (
    MealHistory,
    MealHistoryEntry,
    MealHistoryIngredient,
    NutrientFlags,
    NutrientGapsAPIResponse,
    ProfileSummary,
    SuggestMealsAPIResponse,
    SuggestMealsResult,
)
from app.services.nutrient_analysis_service import (
    DEFAULT_LOOKBACK_DAYS,
    NutrientAnalysisService,
)


_COLD_START_NO_DATA = (
    "Mark at least 1 day complete to start getting personalized suggestions."
)


def _disclaimer(completed_days: int) -> str:
    return (
        f"Recommendations are based on {completed_days} completed day"
        f"{'s' if completed_days != 1 else ''}. "
        "Accuracy improves after 7 completed days of logging."
    )


class AIService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_id = settings.default_user_id

    async def get_nutrient_gaps(self) -> NutrientGapsAPIResponse:
        analysis = await NutrientAnalysisService(self.db).analyze()

        if analysis.completed_days_used == 0:
            # No completed days → no point spending tokens. Surface the
            # disclaimer and an onboarding-friendly summary instead.
            return NutrientGapsAPIResponse(
                flags=NutrientFlags(),
                summary=_COLD_START_NO_DATA,
                suggestions=[],
                completed_days_used=0,
                recommendations_ready=False,
                disclaimer=_COLD_START_NO_DATA,
            )

        profile = await self._get_profile_summary()
        llm = get_llm_provider()
        result = await llm.analyze_nutrient_gaps(analysis.flags, profile)

        return NutrientGapsAPIResponse(
            flags=analysis.flags,
            summary=result.summary,
            suggestions=result.suggestions,
            completed_days_used=analysis.completed_days_used,
            recommendations_ready=analysis.recommendations_ready,
            disclaimer=(
                None
                if analysis.recommendations_ready
                else _disclaimer(analysis.completed_days_used)
            ),
        )

    async def get_meal_suggestions(
        self, lookback_days: int = DEFAULT_LOOKBACK_DAYS
    ) -> SuggestMealsAPIResponse:
        analysis = await NutrientAnalysisService(self.db).analyze(
            lookback_days=lookback_days
        )

        if analysis.completed_days_used == 0:
            return SuggestMealsAPIResponse(
                result=SuggestMealsResult(
                    summary=_COLD_START_NO_DATA,
                    new_meal_suggestions=[],
                    meal_tweaks=[],
                ),
                completed_days_used=0,
                recommendations_ready=False,
                disclaimer=_COLD_START_NO_DATA,
            )

        profile = await self._get_profile_summary()
        meal_history = await self._get_meal_history(lookback_days)
        llm = get_llm_provider()
        result = await llm.suggest_meals(
            flags=analysis.flags,
            profile=profile,
            meal_history=meal_history,
            lookback_days=lookback_days,
        )

        return SuggestMealsAPIResponse(
            result=result,
            completed_days_used=analysis.completed_days_used,
            recommendations_ready=analysis.recommendations_ready,
            disclaimer=(
                None
                if analysis.recommendations_ready
                else _disclaimer(analysis.completed_days_used)
            ),
        )

    async def _get_meal_history(self, lookback_days: int) -> MealHistory:
        """All logged meals for the user within the lookback window —
        completed or not. The LLM uses this to identify recurring meals
        and ground its tweak suggestions in foods the user actually eats."""
        cutoff = date_type.today() - timedelta(days=lookback_days)
        result = await self.db.execute(
            select(DailyLogEntry)
            .options(
                selectinload(DailyLogEntry.ingredients)
                .selectinload(DailyLogIngredient.food_item)
            )
            .where(
                DailyLogEntry.user_id == self.user_id,
                DailyLogEntry.date >= cutoff,
            )
            .order_by(DailyLogEntry.date.desc(), DailyLogEntry.meal_type)
        )
        entries: list[MealHistoryEntry] = []
        for entry in result.scalars().all():
            ingredients = [
                MealHistoryIngredient(
                    name=i.food_item.name if i.food_item else "Unknown",
                    amount_g=float(i.amount_g),
                )
                for i in entry.ingredients
            ]
            if not ingredients:
                continue
            entries.append(
                MealHistoryEntry(
                    date=entry.date,
                    meal_type=entry.meal_type.value,
                    ingredients=ingredients,
                )
            )
        return MealHistory(entries=entries)

    async def _get_profile_summary(self) -> ProfileSummary:
        result = await self.db.execute(
            select(UserProfile).where(UserProfile.user_id == self.user_id)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            return ProfileSummary()
        return ProfileSummary(
            age=profile.age,
            biological_sex_for_recommendations=profile.biological_sex_for_recommendations,
            dietary_preferences=profile.dietary_preferences,
            disliked_foods=profile.disliked_foods,
            health_goals=profile.health_goals,
        )
