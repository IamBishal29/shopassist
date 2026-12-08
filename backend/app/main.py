import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.admin import router as admin_router
from app.api.ask import router as ask_router
from app.api.chat import router as chat_router
from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.middleware import RequestIdMiddleware
from app.db.session import create_engine, create_session_factory
from app.llm.factory import LLMNotConfiguredError, get_llm_client
from app.llm.gemini import GeminiClient
from app.llm.tracing import TracingLLMClient

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    # Creating the engine does not connect; connections open lazily on first use.
    engine = create_engine(settings.database_url)
    app.state.engine = engine
    app.state.session_factory = create_session_factory(engine)
    try:
        app.state.llm = get_llm_client(settings)
    except LLMNotConfiguredError:
        # Boot anyway (health, admin list work); LLM endpoints answer 503 until a key is set.
        logger.warning("GEMINI_API_KEY not set: LLM features disabled")
        app.state.llm = None
    try:
        yield
    finally:
        # The tracing decorator closes its inner client and flushes pending traces.
        if isinstance(app.state.llm, GeminiClient | TracingLLMClient):
            await app.state.llm.aclose()
        await engine.dispose()  # close pooled connections on shutdown


def create_app() -> FastAPI:
    settings = get_settings()  # validate configuration at startup (fail fast)
    configure_logging(settings.log_level)
    app = FastAPI(title="ShopAssist API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestIdMiddleware)
    app.include_router(health_router)
    app.include_router(admin_router)
    app.include_router(ask_router)
    app.include_router(chat_router)
    return app


app = create_app()
