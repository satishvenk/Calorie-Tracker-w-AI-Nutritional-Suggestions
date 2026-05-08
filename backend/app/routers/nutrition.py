from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.nutrient_gaps import NutrientAnalysis
from app.schemas.nutrition import DailyNutritionSummary, NutritionRangeSummary
from app.services.nutrient_analysis_service import (
    DEFAULT_LOOKBACK_DAYS,
    MAX_LOOKBACK_DAYS,
    MIN_LOOKBACK_DAYS,
    NutrientAnalysisService,
)
from app.services.nutrition_service import NutritionService

router = APIRouter(prefix="/nutrition", tags=["nutrition"])


@router.get("/analysis", response_model=NutrientAnalysis)
async def get_nutrient_analysis(
    days: int = Query(
        DEFAULT_LOOKBACK_DAYS,
        ge=MIN_LOOKBACK_DAYS,
        le=MAX_LOOKBACK_DAYS,
        description="Lookback window in days for the rolling-average analysis.",
    ),
    db: AsyncSession = Depends(get_db),
):
    """Deterministic micronutrient classification over the last N
    user-marked-complete days. No AI — fast, suitable for auto-load."""
    return await NutrientAnalysisService(db).analyze(lookback_days=days)


@router.get("/summary", response_model=DailyNutritionSummary | NutritionRangeSummary)
async def get_nutrition_summary(
    date: date | None = Query(None, description="Single date for daily summary"),
    start: date | None = Query(None, description="Start date for range summary"),
    end: date | None = Query(None, description="End date for range summary"),
    db: AsyncSession = Depends(get_db),
):
    """Get nutrition summary for a day or date range.

    Use `date` parameter for a single day summary.
    Use `start` and `end` parameters for a range summary with averages.
    """
    service = NutritionService(db)

    if date:
        return await service.get_daily_summary(date)
    elif start and end:
        return await service.get_range_summary(start, end)
    else:
        # Default to today
        from datetime import date as date_type
        return await service.get_daily_summary(date_type.today())
