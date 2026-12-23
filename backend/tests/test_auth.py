"""The shared API key guards every /api/v1 route and fails closed."""
import re

import httpx
import pytest
import pytest_asyncio

from app.config import settings
from app.database import get_db
from app.main import app

KEY = "test-key"


def api_operations():
    """Every (method, path) under /api/v1, from the schema the app serves."""
    return [
        (method.upper(), re.sub(r"{[^}]+}", "1", path))
        for path, operations in app.openapi()["paths"].items()
        if path.startswith("/api/v1/")
        for method in operations
    ]


@pytest.fixture(autouse=True)
def configured_key(monkeypatch):
    monkeypatch.setattr(settings, "app_api_key", KEY)


@pytest_asyncio.fixture
async def client():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def test_api_operations_are_found():
    assert len(api_operations()) >= 15


@pytest.mark.parametrize("method,path", api_operations())
async def test_every_api_route_refuses_a_missing_key(client, method, path):
    assert (await client.request(method, path)).status_code == 401


@pytest.mark.parametrize("key", ["", "wrong", KEY + "x", "clé".encode()])
async def test_wrong_key_is_refused(client, key):
    response = await client.get("/api/v1/saved-meals", headers={"X-API-Key": key})
    assert response.status_code == 401


@pytest.mark.parametrize("headers", [{}, {"X-API-Key": ""}, {"X-API-Key": KEY}])
async def test_unset_server_key_refuses_everything(client, monkeypatch, headers):
    monkeypatch.setattr(settings, "app_api_key", "")
    response = await client.get("/api/v1/saved-meals", headers=headers)
    assert response.status_code == 503


async def test_correct_key_reaches_the_route(client, db):
    app.dependency_overrides[get_db] = lambda: db
    try:
        response = await client.get("/api/v1/saved-meals", headers={"X-API-Key": KEY})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 200
    assert response.json() == []


async def test_health_stays_open(client):
    assert (await client.get("/health")).status_code == 200
