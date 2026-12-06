from fastapi import FastAPI

from app.api.health import router as health_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    get_settings()  # validate configuration at startup (fail fast)
    app = FastAPI(title="ShopAssist API", version="0.1.0")
    app.include_router(health_router)
    return app


app = create_app()
