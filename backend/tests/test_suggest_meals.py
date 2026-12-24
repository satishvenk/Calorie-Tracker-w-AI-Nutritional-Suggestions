"""The suggest-meals call must leave room for the model's thinking.

Sonnet 5.6 always thinks before it answers, and those tokens count toward
max_tokens. With the limit too low the JSON is cut off and the user gets
the "couldn't read it" fallback instead of meals.
"""
import json
from types import SimpleNamespace

import pytest

import app.providers.llm.claude as claude
from eval.fixtures import FIXTURES

# The longest answer in the 30-case eval on Sonnet 5.6, thinking included.
LONGEST_ANSWER_TOKENS = 2885

ANSWER = json.dumps({
    "summary": "Iron is low.",
    "new_meal_suggestions": [],
    "meal_tweaks": [],
})


class FakeMessages:
    """Cuts the answer off when max_tokens is smaller than it needs."""

    async def create(self, **kwargs):
        fits = kwargs["max_tokens"] >= LONGEST_ANSWER_TOKENS
        return SimpleNamespace(
            stop_reason="end_turn" if fits else "max_tokens",
            content=[
                SimpleNamespace(type="thinking", thinking=""),
                SimpleNamespace(type="text", text=ANSWER if fits else ANSWER[:20]),
            ],
            usage=SimpleNamespace(
                input_tokens=1, output_tokens=1,
                cache_read_input_tokens=0, cache_creation_input_tokens=0,
            ),
        )


@pytest.fixture
def provider(monkeypatch):
    def no_rag():
        raise RuntimeError("no RAG in tests")

    monkeypatch.setattr(claude, "get_rag_provider", no_rag)
    monkeypatch.setattr(claude.settings, "anthropic_api_key", "test")
    provider = claude.ClaudeLLMProvider()
    provider._client = SimpleNamespace(messages=FakeMessages())
    return provider


async def _suggest(provider):
    case = FIXTURES[0]
    return await provider.suggest_meals(
        case.flags, case.profile, case.meal_history, case.lookback_days
    )


async def test_longest_known_answer_is_not_cut_off(provider):
    assert (await _suggest(provider)).summary == "Iron is low."


async def test_cut_off_answer_falls_back_instead_of_raising(provider, monkeypatch):
    monkeypatch.setattr(claude, "_MAX_TOKENS_SUGGEST", 2048)
    result = await _suggest(provider)
    assert result.summary != "Iron is low."
    assert result.new_meal_suggestions == []
