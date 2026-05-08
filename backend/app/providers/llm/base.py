from abc import ABC, abstractmethod

from app.schemas.nutrient_gaps import (
    NutrientFlags,
    NutrientGapsResult,
    ProfileSummary,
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
        """Generate meal suggestions targeting the user's classified gaps.

        Implementations must:
        - Treat `flags` as ground truth (do not let the model re-classify).
        - Return JSON conforming to NutrientGapsResult.
        - Handle malformed model output gracefully — never raise on parse
          errors; return a safe empty result and log instead.
        """
        ...
