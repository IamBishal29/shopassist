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

# Why the assistant handed a question to a human (see docs/learning/11-handoff-and-guardrails.md).
HandoffReason = Literal["user_request", "max_steps", "ungrounded", "no_answer"]
TicketStatus = Literal["open", "closed"]
MessageRole = Literal["user", "assistant"]
