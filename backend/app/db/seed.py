"""Seed ~20 fake demo orders (ids 1031-1050). Idempotent: re-running refreshes them.

Dates are relative to `today`, so the demo always looks current (e.g. #1042 shipped two
days ago and arrives tomorrow). Demo data only: no real customers, no personal data.
"""

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Order

# id, status, payment, total BDT, items, city, courier, placed N days ago,
# ETA in N days (None = no ETA), delivered N days ago (None = not delivered)
_ORDERS: list[tuple[int, str, str, int, int, str, str | None, int, int | None, int | None]] = [
    (1031, "delivered", "bkash", 2450, 2, "Dhaka", "Pathao", 12, None, 10),
    (1032, "delivered", "cod", 890, 1, "Sylhet", "Steadfast", 11, None, 7),
    (1033, "returned", "card", 5600, 1, "Dhaka", "RedX", 15, None, 12),
    (1034, "cancelled", "cod", 1200, 3, "Khulna", None, 9, None, None),
    (1035, "delivered", "nagad", 3150, 4, "Chattogram", "Steadfast", 8, None, 4),
    (1036, "delivered", "card", 760, 1, "Dhaka", "Pathao", 7, None, 5),
    (1037, "shipped", "cod", 4200, 2, "Rajshahi", "Steadfast", 4, 1, None),
    (1038, "packed", "bkash", 1550, 2, "Dhaka", "Pathao", 1, 1, None),
    (1039, "confirmed", "card", 9800, 1, "Dhaka", None, 1, 2, None),
    (1040, "pending", "cod", 650, 1, "Barishal", None, 0, 5, None),
    (1041, "out_for_delivery", "nagad", 2100, 3, "Dhaka", "RedX", 2, 0, None),
    (1042, "shipped", "cod", 1850, 2, "Dhaka", "Pathao", 2, 1, None),
    (1043, "delivered", "bkash", 3400, 2, "Cumilla", "Steadfast", 9, None, 5),
    (1044, "shipped", "card", 12500, 1, "Chattogram", "Steadfast", 3, 2, None),
    (1045, "pending", "bkash", 450, 1, "Dhaka", None, 0, 2, None),
    (1046, "cancelled", "card", 7300, 2, "Dhaka", None, 5, None, None),
    (1047, "packed", "cod", 2750, 3, "Mymensingh", "RedX", 1, 4, None),
    (1048, "delivered", "cod", 1990, 2, "Dhaka", "Pathao", 6, None, 4),
    (1049, "out_for_delivery", "cod", 3600, 2, "Gazipur", "Pathao", 3, 0, None),
    (1050, "shipped", "nagad", 5150, 3, "Chattogram", "Steadfast", 2, 3, None),
]


def demo_orders(today: date) -> list[dict[str, Any]]:
    noon = datetime.combine(today, time(12), tzinfo=UTC)
    rows = []
    for oid, status, pay, total, items, city, courier, placed, eta, delivered in _ORDERS:
        rows.append(
            {
                "id": oid,
                "status": status,
                "payment_method": pay,
                "total_bdt": total,
                "item_count": items,
                "city": city,
                "courier": courier,
                "tracking_code": f"{courier[:2].upper()}{oid}BD" if courier else None,
                "placed_at": noon - timedelta(days=placed),
                "estimated_delivery": today + timedelta(days=eta) if eta is not None else None,
                "delivered_at": noon - timedelta(days=delivered) if delivered is not None else None,
            }
        )
    return rows


async def seed_orders(session: AsyncSession, today: date) -> int:
    """Insert or refresh the demo orders; returns how many rows were written. Caller commits."""
    rows = demo_orders(today)
    statement = insert(Order).values(rows)
    statement = statement.on_conflict_do_update(
        index_elements=[Order.id],
        set_={c: statement.excluded[c] for c in rows[0] if c != "id"},
    )
    await session.execute(statement)
    return len(rows)
