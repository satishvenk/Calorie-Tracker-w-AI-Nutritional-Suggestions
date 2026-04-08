from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.meal import (
    MealCreate,
    MealIngredientCreate,
    MealIngredientResponse,
    MealResponse,
    MealUpdate,
)
from app.services.food_service import FoodService
from app.services.meal_service import MealService

router = APIRouter(prefix="/meals", tags=["meals"])


@router.post("", response_model=MealResponse)
async def create_meal(
    meal_data: MealCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new meal."""
    service = MealService(db)
    meal = await service.create_meal(meal_data)
    return _meal_to_response(meal)


@router.get("", response_model=list[MealResponse])
async def get_meals_for_date(
    date: date = Query(..., description="Date in YYYY-MM-DD format"),
    db: AsyncSession = Depends(get_db),
):
    """Get all meals for a specific date."""
    service = MealService(db)
    meals = await service.get_meals_for_date(date)
    return [_meal_to_response(meal) for meal in meals]


@router.get("/{meal_id}", response_model=MealResponse)
async def get_meal(
    meal_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Get a meal with its ingredients."""
    service = MealService(db)
    meal = await service.get_meal(meal_id)
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")
    return _meal_to_response(meal)


@router.put("/{meal_id}", response_model=MealResponse)
async def update_meal(
    meal_id: int,
    meal_data: MealUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a meal's name and notes."""
    service = MealService(db)
    meal = await service.update_meal(meal_id, meal_data)
    if not meal:
        raise HTTPException(status_code=404, detail="Meal not found")
    return _meal_to_response(meal)


@router.delete("/{meal_id}", status_code=204)
async def delete_meal(
    meal_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Delete a meal and its ingredients."""
    service = MealService(db)
    deleted = await service.delete_meal(meal_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Meal not found")


@router.post("/{meal_id}/ingredients", response_model=MealIngredientResponse)
async def add_ingredient(
    meal_id: int,
    ingredient_data: MealIngredientCreate,
    db: AsyncSession = Depends(get_db),
):
    """Add an ingredient to a meal.

    Nutrition values are calculated and stored at log time.
    """
    # Get the food item first
    food_service = FoodService(db)
    food_item = await food_service.get_by_id(ingredient_data.food_item_id)
    if not food_item:
        raise HTTPException(status_code=404, detail="Food item not found")

    meal_service = MealService(db)
    ingredient = await meal_service.add_ingredient(meal_id, ingredient_data, food_item)
    if not ingredient:
        raise HTTPException(status_code=404, detail="Meal not found")

    return MealIngredientResponse(
        id=ingredient.id,
        meal_id=ingredient.meal_id,
        food_item_id=ingredient.food_item_id,
        amount_g=ingredient.amount_g,
        food_name=food_item.name,
        calories=ingredient.calories,
        protein_g=ingredient.protein_g,
        carbs_g=ingredient.carbs_g,
        fat_g=ingredient.fat_g,
        fiber_g=ingredient.fiber_g,
        sodium_mg=ingredient.sodium_mg,
        potassium_mg=ingredient.potassium_mg,
        vitamin_c_mg=ingredient.vitamin_c_mg,
        vitamin_d_ug=ingredient.vitamin_d_ug,
        iron_mg=ingredient.iron_mg,
        calcium_mg=ingredient.calcium_mg,
        magnesium_mg=ingredient.magnesium_mg,
        vitamin_b12_ug=ingredient.vitamin_b12_ug,
        folate_ug=ingredient.folate_ug,
    )


@router.delete("/{meal_id}/ingredients/{ingredient_id}", status_code=204)
async def remove_ingredient(
    meal_id: int,
    ingredient_id: int,
    db: AsyncSession = Depends(get_db),
):
    """Remove an ingredient from a meal."""
    service = MealService(db)
    removed = await service.remove_ingredient(meal_id, ingredient_id)
    if not removed:
        raise HTTPException(status_code=404, detail="Ingredient not found")


def _meal_to_response(meal) -> MealResponse:
    """Convert a Meal model to MealResponse schema."""
    ingredients = []
    for ing in meal.ingredients:
        ingredients.append(
            MealIngredientResponse(
                id=ing.id,
                meal_id=ing.meal_id,
                food_item_id=ing.food_item_id,
                amount_g=ing.amount_g,
                food_name=ing.food_item.name if ing.food_item else None,
                calories=ing.calories,
                protein_g=ing.protein_g,
                carbs_g=ing.carbs_g,
                fat_g=ing.fat_g,
                fiber_g=ing.fiber_g,
                sodium_mg=ing.sodium_mg,
                vitamin_c_mg=ing.vitamin_c_mg,
                vitamin_d_ug=ing.vitamin_d_ug,
                iron_mg=ing.iron_mg,
                calcium_mg=ing.calcium_mg,
                magnesium_mg=ing.magnesium_mg,
                vitamin_b12_ug=ing.vitamin_b12_ug,
                folate_ug=ing.folate_ug,
            )
        )

    return MealResponse(
        id=meal.id,
        user_id=meal.user_id,
        name=meal.name,
        logged_at=meal.logged_at,
        notes=meal.notes,
        ingredients=ingredients,
    )
