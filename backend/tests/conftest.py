"""Shared fixtures for the agent-layer tests.

These tests need a real Postgres (row locks and the meal_type enum are part
of what's under test). Point TEST_DATABASE_URL at a throwaway database whose
name ends in `_test`; tables are dropped and recreated per test, so the
guard below refuses anything else.

    createdb calorie_tracker_test
    TEST_DATABASE_URL=postgresql+asyncpg://localhost/calorie_tracker_test pytest
"""
import copy
import os
from decimal import Decimal
from types import SimpleNamespace

import pytest
import pytest_asyncio
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.models  # noqa: F401  (registers every table on Base.metadata)
from app.database import Base
from app.models import FoodItem, FoodPortion, User
from app.schemas.food import FoodSearchResult

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://localhost/calorie_tracker_test"
)


@pytest_asyncio.fixture
async def engine():
    url = make_url(TEST_DATABASE_URL)
    if not (url.database or "").endswith("_test"):
        pytest.fail(
            "TEST_DATABASE_URL must point at a database whose name ends in '_test'; "
            f"got {url.database!r}. These tests drop and recreate tables."
        )
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def session_factory(engine):
    return async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


@pytest_asyncio.fixture
async def db(session_factory):
    async with session_factory() as session:
        session.add(User(id=1))
        await session.commit()
        yield session


async def add_food(db, *, external_id, name, calories, portions=(), brand=None):
    """Insert a cached food item (source 'fake') with optional portions
    given as (label, gram_weight) pairs."""
    food = FoodItem(
        external_id=external_id,
        source="fake",
        name=name,
        brand=brand,
        calories_per_100g=Decimal(str(calories)) if calories is not None else None,
        protein_per_100g=Decimal("10"),
        carbs_per_100g=Decimal("5"),
        fat_per_100g=Decimal("1"),
    )
    food.portions = [
        FoodPortion(label=label, gram_weight=Decimal(str(grams)), sort_order=i)
        for i, (label, grams) in enumerate(portions)
    ]
    db.add(food)
    await db.commit()
    return food


class FakeFoodProvider:
    """Stands in for USDA/Nutritionix. `catalog` maps a search query to the
    FoodSearchResult list it should return."""

    def __init__(self, catalog=None, raise_on_search=False):
        self.catalog = catalog or {}
        self.raise_on_search = raise_on_search
        self.search_queries = []

    async def search(self, query, page_size=25):
        self.search_queries.append(query)
        if self.raise_on_search:
            raise RuntimeError("provider is down")
        return self.catalog.get(query, [])

    async def get_food_details(self, external_id):
        return None  # tests seed foods into the cache directly

    def cache_key_for(self, external_id):
        return external_id, "fake"


@pytest.fixture
def fake_provider(monkeypatch):
    provider = FakeFoodProvider()
    monkeypatch.setattr(
        "app.services.food_service.get_food_search_provider", lambda: provider
    )
    return provider


def search_result(external_id, name, calories, brand=None):
    return FoodSearchResult(
        external_id=external_id,
        source="fake",
        name=name,
        brand=brand,
        calories_per_100g=calories,
        protein_per_100g=1.0,
        carbs_per_100g=1.0,
        fat_per_100g=1.0,
    )


# ----------------------------------------------------------------------
# Fake model client: plays back a script of responses and records exactly
# what was sent on each call (deep-copied, because the loop mutates the
# messages list in place).
# ----------------------------------------------------------------------
def text(value):
    return SimpleNamespace(type="text", text=value)


def tool_use(tool_id, name, **tool_input):
    return SimpleNamespace(type="tool_use", id=tool_id, name=name, input=tool_input)


def reply(*content, stop_reason=None):
    has_tools = any(b.type == "tool_use" for b in content)
    return SimpleNamespace(
        content=list(content),
        stop_reason=stop_reason or ("tool_use" if has_tools else "end_turn"),
        usage=SimpleNamespace(
            input_tokens=100,
            output_tokens=20,
            cache_read_input_tokens=0,
            cache_creation_input_tokens=0,
        ),
    )


class FakeClient:
    def __init__(self, script, repeat_last=False):
        self._script = list(script)
        self._repeat_last = repeat_last
        self.calls = []
        self.messages = SimpleNamespace(create=self._create)

    async def _create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        if len(self._script) > 1 or not self._repeat_last:
            return self._script.pop(0)
        return self._script[0]
