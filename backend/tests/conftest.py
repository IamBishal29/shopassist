import os
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.models import Conversation, Document, HandoffTicket, Order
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


@pytest.fixture
async def db_session(require_db: None) -> AsyncIterator[AsyncSession]:
    """A session inside an outer transaction that is rolled back: tests never leak rows.

    Code under test may commit or use savepoints; with join_transaction_mode
    "create_savepoint" those become savepoints inside the outer transaction.
    Tables start empty: rows from local manual testing are hidden here and restored
    by the rollback, so tests never depend on (or damage) local data.
    """
    engine = create_engine(get_settings().database_url)
    async with engine.connect() as conn:
        outer = await conn.begin()
        session = AsyncSession(
            bind=conn, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        await session.execute(delete(Document))  # chunks go too (ON DELETE CASCADE)
        await session.execute(delete(Order))
        await session.execute(delete(HandoffTicket))
        await session.execute(delete(Conversation))  # messages go too (CASCADE)
        try:
            yield session
        finally:
            await session.close()
            await outer.rollback()
    await engine.dispose()
