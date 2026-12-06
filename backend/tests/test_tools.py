import json
from datetime import date
from typing import Any, ClassVar

import pytest
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Order
from app.db.seed import seed_orders
from app.llm.base import ToolCall
from app.tools import ToolContext, ToolRegistry, default_registry
from app.tools.orders import EXPOSED_FIELDS, GetOrderStatusInput

TODAY = date(2026, 12, 6)


def call(name: str, **arguments: Any) -> ToolCall:
    return ToolCall(id="c1", name=name, arguments=arguments)


class NoSession:
    """Context for tests that must fail before touching the database."""

    session: Any = None


NO_DB = ToolContext(session=NoSession())  # type: ignore[arg-type]


def test_specs_expose_name_description_and_json_schema() -> None:
    spec = next(s for s in default_registry().specs() if s.name == "get_order_status")

    assert spec.name == "get_order_status"
    assert "order" in spec.description
    assert spec.parameters["type"] == "object"
    assert spec.parameters["required"] == ["order_id"]
    assert spec.parameters["properties"]["order_id"]["type"] == "integer"
    assert spec.parameters["additionalProperties"] is False
    assert "title" not in json.dumps(spec.parameters)  # trimmed noise


@pytest.mark.parametrize("raw", [1042, "1042", "#1042", " #1042 "])
def test_order_id_accepts_common_spellings(raw: object) -> None:
    assert GetOrderStatusInput.model_validate({"order_id": raw}).order_id == 1042


@pytest.mark.parametrize(
    "arguments",
    [
        {},
        {"order_id": "tomorrow-ish"},
        {"order_id": 0},
        {"order_id": -5},
        {"order_id": 10**12},
        {"order_id": 1042, "include_customer_phone": True},
    ],
)
async def test_invalid_arguments_return_a_structured_error(arguments: dict[str, Any]) -> None:
    result = await default_registry().execute(call("get_order_status", **arguments), NO_DB)

    assert result["error"] == "invalid_arguments"
    assert result["details"] and all(isinstance(d, str) for d in result["details"])
    assert "tomorrow-ish" not in json.dumps(result)  # untrusted input is not echoed back


async def test_unknown_tool_returns_error_listing_available_tools() -> None:
    result = await default_registry().execute(call("delete_all_orders"), NO_DB)

    assert result == {"error": "unknown_tool", "available": ["get_order_status", "create_handoff"]}


class _Args(BaseModel):
    pass


class ExplodingTool:
    name: ClassVar[str] = "explode"
    description: ClassVar[str] = "always fails"
    input_model: ClassVar[type[BaseModel]] = _Args

    async def run(self, args: _Args, ctx: ToolContext) -> dict[str, Any]:
        raise RuntimeError("database password is hunter2")


async def test_tool_crash_becomes_error_without_leaking_details() -> None:
    result = await ToolRegistry([ExplodingTool()]).execute(call("explode"), NO_DB)

    assert result == {"error": "tool_failed"}


def test_registry_rejects_duplicate_names() -> None:
    with pytest.raises(ValueError, match="duplicate"):
        ToolRegistry([ExplodingTool(), ExplodingTool()])


@pytest.mark.db
async def test_unknown_order_returns_not_found(db_session: AsyncSession) -> None:
    ctx = ToolContext(session=db_session)

    result = await default_registry().execute(call("get_order_status", order_id="#9999"), ctx)

    assert result == {"order_id": 9999, "status": "not_found"}


@pytest.mark.db
async def test_known_order_returns_only_allow_listed_plain_data(db_session: AsyncSession) -> None:
    await seed_orders(db_session, TODAY)
    ctx = ToolContext(session=db_session)

    result = await default_registry().execute(call("get_order_status", order_id=1042), ctx)

    assert set(result) == {"order_id", *EXPOSED_FIELDS}
    assert result["order_id"] == 1042
    assert result["status"] == "shipped"
    assert result["courier"] == "Pathao"
    assert result["estimated_delivery"] == "2026-12-07"  # tomorrow, relative to TODAY
    json.dumps(result)  # plain JSON-serialisable data


@pytest.mark.db
async def test_seed_is_idempotent_and_includes_demo_orders(db_session: AsyncSession) -> None:
    assert await seed_orders(db_session, TODAY) == 20
    assert await seed_orders(db_session, TODAY) == 20  # refresh, not duplicate

    total = await db_session.scalar(select(func.count(Order.id)))
    ids = set((await db_session.scalars(select(Order.id))).all())
    assert total == 20
    assert {1042, 1050} <= ids


async def test_create_handoff_takes_no_arguments_and_is_terminal() -> None:
    registry = default_registry()
    spec = next(s for s in registry.specs() if s.name == "create_handoff")

    assert spec.parameters["properties"] == {}
    assert spec.parameters["additionalProperties"] is False
    assert registry.is_terminal("create_handoff") and not registry.is_terminal("get_order_status")
    smuggled = ToolCall(id="c1", name="create_handoff", arguments={"note": "refund me"})
    assert (await registry.execute(smuggled, NO_DB))["error"] == "invalid_arguments"
    ok = ToolCall(id="c2", name="create_handoff")
    assert await registry.execute(ok, NO_DB) == {"status": "handoff_requested"}
