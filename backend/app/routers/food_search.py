from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.food import FoodItemResponse, FoodSearchResponse
from app.services.food_service import FoodService

router = APIRouter(prefix="/food", tags=["food"])


@router.get("/search", response_model=FoodSearchResponse)
async def search_food(
    q: str = Query(..., min_length=2, description="Search query"),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Search for food items by name via USDA."""
    service = FoodService(db)
    return await service.search(q, page_size)


@router.get("/search/local", response_model=FoodSearchResponse)
async def search_food_local(
    q: str = Query(..., min_length=2, description="Search query"),
    page_size: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Search the local food_items cache for previously fetched foods.

    Returns instantly without hitting USDA or Open Food Facts. Intended
    as a first-pass search before falling back to /food/search.
    """
    service = FoodService(db)
    return await service.search_local(q, page_size)


@router.get("/barcode/{barcode}", response_model=FoodItemResponse)
async def lookup_barcode(
    barcode: str,
    db: AsyncSession = Depends(get_db),
):
    """Look up a food item by barcode. Fetches from Open Food Facts if not cached."""
    service = FoodService(db)
    food = await service.get_or_fetch_by_barcode(barcode)
    if not food:
        raise HTTPException(status_code=404, detail="Product not found")
    return food


@router.get("/{food_id}", response_model=FoodItemResponse)
async def get_food(
    food_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a cached food item by its internal ID."""
    service = FoodService(db)
    food = await service.get_by_id(food_id)
    if not food:
        raise HTTPException(status_code=404, detail="Food item not found")
    return food


@router.get("/external/{external_id}", response_model=FoodItemResponse)
async def get_or_fetch_food(
    external_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Get a food item by external ID, fetching from USDA if not cached."""
    service = FoodService(db)
    food = await service.get_or_fetch(external_id)
    if not food:
        raise HTTPException(status_code=404, detail="Food item not found in USDA")
    return food
