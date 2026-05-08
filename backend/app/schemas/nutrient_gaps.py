"""Shared schemas for nutrient-gap analysis.

NutrientFlags is the structured output of NutrientAnalysisService —
the deterministic classification step. The LLMProvider consumes this
object verbatim; it does not re-analyse raw nutrient totals.

SuggestMealsResult is the AI-generated meal-suggestion response.
"""
from datetime import date as date_type

from pydantic import BaseModel, Field


class DeficiencyFlag(BaseModel):
    nutrient: str
    average_intake: float
    rda: float
    unit: str
    percent_of_rda: float


class ExceedanceFlag(BaseModel):
    nutrient: str
    average_intake: float
    upper_limit: float
    unit: str
    percent_of_ul: float


class WithinRangeFlag(BaseModel):
    nutrient: str
    average_intake: float
    rda: float
    unit: str
    percent_of_rda: float


class NutrientFlags(BaseModel):
    """Deterministic classification of the user's last-7-day intake."""
    deficiencies: list[DeficiencyFlag] = Field(default_factory=list)
    exceedances: list[ExceedanceFlag] = Field(default_factory=list)
    within_range: list[WithinRangeFlag] = Field(default_factory=list)


class ProfileSummary(BaseModel):
    """Subset of user profile passed to the LLM. Kept narrow on purpose —
    only the fields the prompt actually uses."""
    age: int | None = None
    biological_sex_for_recommendations: str | None = None
    dietary_preferences: list[str] | None = None
    disliked_foods: list[str] | None = None
    health_goals: str | None = None


class IngredientRef(BaseModel):
    """An ingredient in an AI-suggested meal. amount_g is best-effort —
    Claude may or may not specify a precise gram weight."""
    name: str
    amount_g: float | None = None


class EstimatedMacros(BaseModel):
    """Rough macronutrient estimate for a suggested meal. All optional —
    Claude may decline to estimate fields it is not confident about."""
    calories: float | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None


class MealSuggestion(BaseModel):
    """One AI-generated meal suggestion targeting a user's gaps."""
    name: str
    description: str
    addresses: list[str] = Field(
        default_factory=list,
        description="Nutrients this suggestion is intended to address.",
    )
    ingredients: list[IngredientRef] = Field(default_factory=list)
    estimated_macros: EstimatedMacros | None = None


class MealTweak(BaseModel):
    """A specific change to one of the user's existing meals."""
    change: str = Field(
        description="What to do, in plain language (e.g. 'Add 1 tbsp chia seeds')."
    )
    addresses: list[str] = Field(default_factory=list)


class ExistingMealTweaks(BaseModel):
    """A set of tweaks to a recurring meal the user already eats."""
    existing_meal_description: str = Field(
        description="Short description of the meal being tweaked, "
        "drawn from the user's history."
    )
    tweaks: list[MealTweak] = Field(default_factory=list)


class MealHistoryIngredient(BaseModel):
    name: str
    amount_g: float


class MealHistoryEntry(BaseModel):
    date: date_type
    meal_type: str
    ingredients: list[MealHistoryIngredient]


class MealHistory(BaseModel):
    """Lookback-window meal history fed to the LLM as context for
    pattern-spotting and tweak suggestions."""
    entries: list[MealHistoryEntry] = Field(default_factory=list)


class NutrientGapsResult(BaseModel):
    """AI response for the deprecated POST /ai/nutrient-gaps.

    Will be removed in step D once iOS is fully migrated to the
    suggest-meals endpoint.
    """
    summary: str
    suggestions: list[MealSuggestion]


class SuggestMealsResult(BaseModel):
    """AI response for POST /ai/suggest-meals.

    Two flavours of recommendation — full new meals targeting the
    deficiency profile, plus tweaks to meals the user already eats
    frequently. Either list may be empty depending on what the model
    finds in the meal history.
    """
    summary: str
    new_meal_suggestions: list[MealSuggestion] = Field(default_factory=list)
    meal_tweaks: list[ExistingMealTweaks] = Field(default_factory=list)


class SuggestMealsAPIResponse(BaseModel):
    """Wrapper for POST /ai/suggest-meals — adds the same cold-start
    metadata as the analysis endpoint so the iOS UI can render the
    disclaimer consistently."""
    result: SuggestMealsResult
    completed_days_used: int
    recommendations_ready: bool
    disclaimer: str | None = None


class NutrientAnalysis(BaseModel):
    """Deterministic output of NutrientAnalysisService — classification
    only, no AI. Consumed both by the AI endpoint (as flags fed to the
    prompt) and by future read-only nutrition endpoints (e.g. a UI
    breakdown of recent intake)."""
    flags: NutrientFlags
    completed_days_used: int
    recommendations_ready: bool


class NutrientGapsAPIResponse(BaseModel):
    """Response for POST /ai/nutrient-gaps.

    Combines the deterministic classification (`flags`,
    `completed_days_used`) with the AI-generated content (`summary`,
    `suggestions`). `disclaimer` is non-null while
    `recommendations_ready` is false; the iOS UI surfaces it
    prominently and hides it once the user has 7 completed days.
    """
    flags: NutrientFlags
    summary: str
    suggestions: list[MealSuggestion]
    completed_days_used: int
    recommendations_ready: bool
    disclaimer: str | None = None
