from abc import ABC, abstractmethod

from app.schemas.nutrient_gaps import (
    MealHistory,
    NutrientFlags,
    NutrientGapsResult,
    ProfileSummary,
    SuggestMealsResult,
)


class LLMProvider(ABC):
    """Abstract LLM provider.

    Methods take structured inputs (Pydantic schemas) and return structured
    outputs. Prompt construction and JSON parsing live inside the
    implementation — service and router layers never see prompt text or
    raw model responses. Per the architecture, RAG retrieval is also an
    implementation detail of the provider.
    """

    @abstractmethod
    async def analyze_nutrient_gaps(
        self,
        flags: NutrientFlags,
        profile: ProfileSummary,
    ) -> NutrientGapsResult:
        """Deprecated — use suggest_meals. Retained for the legacy
        /ai/nutrient-gaps endpoint until iOS migrates."""
        ...

    @abstractmethod
    async def suggest_meals(
        self,
        flags: NutrientFlags,
        profile: ProfileSummary,
        meal_history: MealHistory,
        lookback_days: int,
    ) -> SuggestMealsResult:
        """Generate two flavours of meal recommendation:
        - Full new meals targeting the user's deficiencies
        - Tweaks to recurring meals already in their history

        Implementations must:
        - Treat `flags` as ground truth.
        - Return JSON conforming to SuggestMealsResult.
        - Handle malformed model output gracefully.
        """
        ...
