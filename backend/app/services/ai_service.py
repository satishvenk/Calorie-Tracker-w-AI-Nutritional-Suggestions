"""Orchestration for AI endpoints.

Pulls the deterministic flags from NutrientAnalysisService, hands them
to the configured LLM provider, and wraps the response with cold-start
metadata so the iOS UI can show / hide the disclaimer.
"""
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models import UserProfile
from app.providers.llm import get_llm_provider
from app.schemas.nutrient_gaps import (
    NutrientFlags,
    NutrientGapsAPIResponse,
    ProfileSummary,
)
from app.services.nutrient_analysis_service import NutrientAnalysisService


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
