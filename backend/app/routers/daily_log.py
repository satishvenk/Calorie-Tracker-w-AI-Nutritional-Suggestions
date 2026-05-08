from datetime import date as date_type

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.meal_type import MealType
from app.schemas.daily_log import AddIngredientsRequest, DailyLogResponse
from app.services.daily_log_service import DailyLogService

router = APIRouter(prefix="/log", tags=["log"])


@router.get("/{log_date}", response_model=DailyLogResponse)
async def get_day(log_date: date_type, db: AsyncSession = Depends(get_db)):
    """Full day view: four meal blocks plus daily totals."""
    service = DailyLogService(db)
    return await service.get_day(log_date)


# Static paths must come before /{log_date}/{meal_type} so FastAPI does
# not interpret "complete" / "uncomplete" as a MealType enum value.
@router.post("/{log_date}/complete", response_model=DailyLogResponse)
async def complete_day(log_date: date_type, db: AsyncSession = Depends(get_db)):
    """Mark the day's logging as done — required for nutrient analysis."""
    service = DailyLogService(db)
    return await service.complete_day(log_date)


@router.post("/{log_date}/uncomplete", response_model=DailyLogResponse)
async def uncomplete_day(log_date: date_type, db: AsyncSession = Depends(get_db)):
    """Reverse a prior complete_day call."""
    service = DailyLogService(db)
    return await service.uncomplete_day(log_date)


@router.post("/{log_date}/{meal_type}", response_model=DailyLogResponse)
async def add_ingredients(
    log_date: date_type,
    meal_type: MealType,
    payload: AddIngredientsRequest,
    db: AsyncSession = Depends(get_db),
):
    """Add one or more ingredients to a meal block."""
    service = DailyLogService(db)
    return await service.add_ingredients(log_date, meal_type, payload.ingredients)


@router.post(
    "/{log_date}/{meal_type}/from-saved-meal/{saved_meal_id}",
    response_model=DailyLogResponse,
)
async def add_from_saved_meal(
    log_date: date_type,
    meal_type: MealType,
    saved_meal_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Copy a saved meal's ingredients into the day's block."""
    service = DailyLogService(db)
    return await service.add_from_saved_meal(log_date, meal_type, saved_meal_id)


@router.delete("/entries/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entry(entry_id: int, db: AsyncSession = Depends(get_db)):
    """Clear a whole meal block."""
    service = DailyLogService(db)
    await service.delete_entry(entry_id)


@router.delete("/ingredients/{ingredient_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_ingredient(
    ingredient_id: int, db: AsyncSession = Depends(get_db)
):
    """Remove a single ingredient from a meal block."""
    service = DailyLogService(db)
    await service.delete_ingredient(ingredient_id)
