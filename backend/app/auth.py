"""Shared API key check for every /api/v1 route.

This only proves the caller is our own app. It does not identify a user:
user_id is still hardcoded until real auth lands in Phase 5.
"""
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from app.config import settings

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def require_api_key(api_key: str | None = Security(_api_key_header)) -> None:
    expected = settings.app_api_key
    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="APP_API_KEY is not configured on the server",
        )
    # Bytes, because compare_digest rejects non-ASCII str input.
    if not secrets.compare_digest((api_key or "").encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid API key",
        )
