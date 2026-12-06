"""Shared FastAPI dependencies (the DI registrations of the API layer)."""

import secrets
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.llm.base import LLMClient


def require_admin(
    settings: Annotated[Settings, Depends(get_settings)],
    x_admin_key: Annotated[str | None, Header()] = None,
) -> None:
    expected = settings.admin_key.get_secret_value()
    # compare_digest takes the same time for any wrong key: no timing side channel.
    if x_admin_key is None or not secrets.compare_digest(x_admin_key, expected):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing admin key")


def get_llm(request: Request) -> LLMClient:
    llm: LLMClient | None = request.app.state.llm
    if llm is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "LLM is not configured")
    return llm
