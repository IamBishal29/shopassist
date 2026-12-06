"""Seed or refresh the demo orders: `uv run python -m scripts.seed_orders`."""

import asyncio
from datetime import date

from app.core.config import get_settings
from app.db.seed import seed_orders
from app.db.session import create_engine, create_session_factory


async def main() -> None:
    engine = create_engine(get_settings().database_url)
    async with create_session_factory(engine)() as session:
        count = await seed_orders(session, date.today())
        await session.commit()
    await engine.dispose()
    print(f"seeded {count} demo orders (ids 1031-1050)")


if __name__ == "__main__":
    asyncio.run(main())
