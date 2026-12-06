import asyncio
import logging
from typing import Literal

from fastapi import APIRouter, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncEngine

from app.db.session import ping

router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)

READY_TIMEOUT_SECONDS = 2.0


class HealthResponse(BaseModel):
    status: Literal["ok"]


class ReadinessResponse(BaseModel):
    status: Literal["ready", "unavailable"]


@router.get("/health")
async def health() -> HealthResponse:
    """Liveness: the process is up. Never touches dependencies, so a DB outage
    does not make the orchestrator restart a healthy process."""
    return HealthResponse(status="ok")


@router.get(
    "/health/ready",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def ready(request: Request, response: Response) -> ReadinessResponse:
    """Readiness: dependencies answer, so this instance can take traffic."""
    engine: AsyncEngine = request.app.state.engine
    try:
        await asyncio.wait_for(ping(engine), timeout=READY_TIMEOUT_SECONDS)
    except Exception as exc:  # any failure means "not ready"; details stay in logs
        logger.warning("readiness check failed: %s", type(exc).__name__)
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return ReadinessResponse(status="unavailable")
    return ReadinessResponse(status="ready")
