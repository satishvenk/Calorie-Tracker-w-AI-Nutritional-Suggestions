from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.nutrient_gaps import NutrientGapsAPIResponse
from app.services.ai_service import AIService

router = APIRouter(prefix="/ai", tags=["ai"])


@router.post("/nutrient-gaps", response_model=NutrientGapsAPIResponse)
async def nutrient_gaps(db: AsyncSession = Depends(get_db)):
    """Analyse the user's last 7 completed days, classify deficiencies
    and exceedances against NIH RDIs, and return AI-generated meal
    suggestions targeting the gaps.

    Cold-start days (< 7 completed) get a `disclaimer` field; the iOS
    UI hides it once `recommendations_ready` is true.
    """
    return await AIService(db).get_nutrient_gaps()
