"""LLM provider package — config-selected Claude impl today, future
home for any swap."""
from app.config import settings
from app.providers.llm.base import LLMProvider
from app.providers.llm.claude import ClaudeLLMProvider


def get_llm_provider() -> LLMProvider:
    """Return the configured LLM provider singleton.

    Instantiates per call; the SDK client is cheap. If we later keep
    the client warm we can cache here.
    """
    if settings.llm_provider == "claude":
        return ClaudeLLMProvider()
    raise ValueError(
        f"Unsupported llm_provider={settings.llm_provider!r}. "
        "Set LLM_PROVIDER=claude or add a new provider implementation."
    )


__all__ = ["LLMProvider", "ClaudeLLMProvider", "get_llm_provider"]
