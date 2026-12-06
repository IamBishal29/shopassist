"""Retry with exponential backoff and full jitter, for transient LLM failures only."""

import asyncio
import logging
import random
from collections.abc import Awaitable, Callable

import httpx

from app.llm.errors import LLMHTTPError

logger = logging.getLogger(__name__)

Sleep = Callable[[float], Awaitable[None]]


def is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, LLMHTTPError):
        return exc.retryable
    # Timeouts and dropped connections are transient too.
    return isinstance(exc, httpx.TimeoutException | httpx.NetworkError)


def backoff_delay(
    attempt: int,
    base: float = 0.5,
    cap: float = 8.0,
    rand: Callable[[], float] = random.random,
) -> float:
    """Full jitter: random in [0, min(cap, base * 2.0**attempt)]. Spreads out retrying clients."""
    return rand() * min(cap, base * 2.0**attempt)


async def with_retry[T](
    call: Callable[[], Awaitable[T]],
    *,
    max_retries: int,
    operation: str,
    sleep: Sleep = asyncio.sleep,
    rand: Callable[[], float] = random.random,
    max_retry_after: float = 30.0,
) -> tuple[T, int]:
    """Run `call`, retrying transient failures. Returns (result, attempts used)."""
    attempt = 0
    while True:
        try:
            return await call(), attempt + 1
        except Exception as exc:
            if attempt >= max_retries or not is_retryable(exc):
                raise
            delay = backoff_delay(attempt, rand=rand)
            if isinstance(exc, LLMHTTPError) and exc.retry_after is not None:
                delay = max(delay, min(exc.retry_after, max_retry_after))
            logger.warning(
                "llm retry",
                extra={
                    "operation": operation,
                    "attempt": attempt + 1,
                    "error": type(exc).__name__,
                    "status": getattr(exc, "status_code", None),
                    "delay_s": round(delay, 2),
                },
            )
            await sleep(delay)
            attempt += 1
