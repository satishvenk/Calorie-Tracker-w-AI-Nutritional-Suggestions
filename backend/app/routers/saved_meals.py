from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.saved_meal import SavedMealCreate, SavedMealResponse, SavedMealUpdate
from app.services.saved_meal_service import SavedMealService

router = APIRouter(prefix="/saved-meals", tags=["saved-meals"])


@router.get("", response_model=list[SavedMealResponse])
async def list_saved_meals(db: AsyncSession = Depends(get_db)):
    service = SavedMealService(db)
    return await service.list_meals()


@router.post("", response_model=SavedMealResponse, status_code=status.HTTP_201_CREATED)
async def create_saved_meal(
    payload: SavedMealCreate, db: AsyncSession = Depends(get_db)
):
    service = SavedMealService(db)
    return await service.create_meal(payload)


@router.get("/{meal_id}", response_model=SavedMealResponse)
async def get_saved_meal(meal_id: int, db: AsyncSession = Depends(get_db)):
    service = SavedMealService(db)
    return await service.get_meal(meal_id)


@router.put("/{meal_id}", response_model=SavedMealResponse)
async def update_saved_meal(
    meal_id: int,
    payload: SavedMealUpdate,
    db: AsyncSession = Depends(get_db),
):
    service = SavedMealService(db)
    return await service.update_meal(meal_id, payload)


@router.delete("/{meal_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_saved_meal(meal_id: int, db: AsyncSession = Depends(get_db)):
    service = SavedMealService(db)
    await service.delete_meal(meal_id)
