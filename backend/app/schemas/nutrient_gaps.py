"""Shared schemas for nutrient-gap analysis.

NutrientFlags is the structured output of NutrientAnalysisService —
the deterministic classification step. The LLMProvider consumes this
object verbatim; it does not re-analyse raw nutrient totals.

NutrientGapsResult is the AI-generated meal-suggestion response.
"""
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


class MealSuggestion(BaseModel):
    """One AI-generated meal suggestion targeting a user's gaps."""
    name: str
    description: str
    addresses: list[str] = Field(
        default_factory=list,
        description="Nutrients this suggestion is intended to address.",
    )


class NutrientGapsResult(BaseModel):
    """AI response for POST /ai/nutrient-gaps.

    `summary` is a short natural-language framing for the UI; `suggestions`
    are the actionable meals. Both are produced by the LLM.
    """
    summary: str
    suggestions: list[MealSuggestion]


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
