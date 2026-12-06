"""Value sets shared by the database (CHECK constraints) and the API (Pydantic types)."""

from typing import Literal

OrderStatus = Literal[
    "pending",
    "confirmed",
    "packed",
    "shipped",
    "out_for_delivery",
    "delivered",
    "cancelled",
    "returned",
]
PaymentMethod = Literal["cod", "card", "bkash", "nagad"]
