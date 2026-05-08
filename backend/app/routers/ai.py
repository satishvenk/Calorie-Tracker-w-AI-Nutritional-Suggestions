from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.nutrient_gaps import NutrientGapsAPIResponse, SuggestMealsAPIResponse
from app.services.ai_service import AIService
from app.services.nutrient_analysis_service import (
    DEFAULT_LOOKBACK_DAYS,
    MAX_LOOKBACK_DAYS,
    MIN_LOOKBACK_DAYS,
)

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/nutrient-gaps", response_model=NutrientGapsAPIResponse, deprecated=True)
async def nutrient_gaps(db: AsyncSession = Depends(get_db)):
    """Deprecated. Use GET /nutrition/analysis for flags and
    POST /ai/suggest-meals for AI suggestions. Will be removed once
    iOS migrates."""
    return await AIService(db).get_nutrient_gaps()


@router.post("/suggest-meals", response_model=SuggestMealsAPIResponse)
async def suggest_meals(
    days: int = Query(
        DEFAULT_LOOKBACK_DAYS,
        ge=MIN_LOOKBACK_DAYS,
        le=MAX_LOOKBACK_DAYS,
        description="Lookback window for both nutrient analysis and meal history.",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Generate two flavours of personalised meal recommendation:

    - **new_meal_suggestions** — full new meals targeting the user's
      flagged deficiencies, with ingredients and rough macros.
    - **meal_tweaks** — targeted changes to recurring meals already in
      the user's history (e.g. "add 1 tbsp chia to your usual yogurt
      bowl").

    Uses the same lookback window for both nutrient analysis and meal
    history context so the suggestions reflect a single timeframe.
    """
    return await AIService(db).get_meal_suggestions(lookback_days=days)
