import os

import pytest

from app.core.config import get_settings
from app.db.session import create_engine, ping


@pytest.fixture
async def require_db() -> None:
    """Skip DB tests when Postgres is down locally; fail instead when REQUIRE_DB=1 (CI)."""
    engine = create_engine(get_settings().database_url)
    try:
        await ping(engine)
    except Exception as exc:
        if os.environ.get("REQUIRE_DB") == "1":
            pytest.fail(f"Postgres required but unreachable: {type(exc).__name__}")
        pytest.skip("Postgres not running (docker compose up -d db)")
    finally:
        await engine.dispose()
