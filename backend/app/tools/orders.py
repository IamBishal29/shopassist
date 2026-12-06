"""get_order_status: look up a (demo) order by its number."""

from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.db.repositories import OrderOut, OrderRepository
from app.tools.base import ToolContext, ToolResult

# Explicit allow-list: a new column never reaches the model unless added here on purpose.
EXPOSED_FIELDS = (
    "status",
    "payment_method",
    "item_count",
    "total_bdt",
    "city",
    "courier",
    "tracking_code",
    "placed_at",
    "estimated_delivery",
    "delivered_at",
)


class GetOrderStatusInput(BaseModel):
    model_config = ConfigDict(extra="forbid")  # no smuggled extra arguments

    order_id: int = Field(
        ge=1, le=99_999_999, description="The order number, digits only, e.g. 1042."
    )

    @field_validator("order_id", mode="before")
    @classmethod
    def _strip_hash(cls, value: Any) -> Any:
        # Models (and customers) often write "#1042" or " 1042 ".
        if isinstance(value, str):
            return value.strip().removeprefix("#").strip()
        return value


class GetOrderStatusTool:
    name: ClassVar[str] = "get_order_status"
    description: ClassVar[str] = (
        "Look up the current status of a customer's order by its order number: "
        "status, courier, tracking code and estimated delivery date. Use it whenever the "
        "customer asks where an order is or when it will arrive."
    )
    input_model: ClassVar[type[BaseModel]] = GetOrderStatusInput

    async def run(self, args: GetOrderStatusInput, ctx: ToolContext) -> ToolResult:
        order = await OrderRepository(ctx.session).get(args.order_id)
        if order is None:
            return {"order_id": args.order_id, "status": "not_found"}
        return {"order_id": order.id, **_exposed(order)}


def _exposed(order: OrderOut) -> dict[str, Any]:
    data = order.model_dump(mode="json")  # dates as ISO strings: plain JSON for the model
    return {field: data[field] for field in EXPOSED_FIELDS}
