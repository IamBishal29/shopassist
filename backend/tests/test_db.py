import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import create_engine, get_session
from app.main import create_app

pytestmark = [pytest.mark.db, pytest.mark.usefixtures("require_db")]


async def test_migration_enabled_pgvector() -> None:
    # Requires `alembic upgrade head` (CI runs it before pytest).
    engine = create_engine(get_settings().database_url)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
            version = result.scalar_one_or_none()
            distance = await conn.execute(text("SELECT '[1,0]'::vector <=> '[0,1]'::vector"))
            cosine_distance = distance.scalar_one()
    finally:
        await engine.dispose()

    assert version is not None, "run `uv run alembic upgrade head` first"
    assert cosine_distance == pytest.approx(1.0)  # orthogonal vectors


def test_get_session_dependency_runs_queries() -> None:
    app: FastAPI = create_app()

    @app.get("/_test/one")
    async def one(session: AsyncSession = Depends(get_session)) -> int:  # noqa: B008
        return int((await session.execute(text("SELECT 1"))).scalar_one())

    with TestClient(app) as client:
        response = client.get("/_test/one")

    assert response.json() == 1
