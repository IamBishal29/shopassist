"""Tool framework: typed tools the model may call, a registry, and safe execution.

Each tool declares a Pydantic input model. The JSON Schema the model sees is generated
from that same model, so the "form" and its validation cannot drift apart. Arguments
come from the model, so they are untrusted input and are validated before the tool runs.
`execute` never raises: failures become structured error results the model can read.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, ClassVar, Protocol

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.llm.base import ToolCall, ToolSpec

logger = logging.getLogger(__name__)

ToolResult = dict[str, Any]  # plain JSON-serialisable data, sent back to the model


@dataclass(frozen=True)
class ToolContext:
    session: AsyncSession


class Tool(Protocol):
    name: ClassVar[str]
    description: ClassVar[str]
    input_model: ClassVar[type[BaseModel]]

    async def run(self, args: Any, ctx: ToolContext) -> ToolResult: ...


class ToolRegistry:
    def __init__(self, tools: Sequence[Tool]) -> None:
        self._tools = {tool.name: tool for tool in tools}
        if len(self._tools) != len(tools):
            raise ValueError("duplicate tool names")

    @property
    def names(self) -> list[str]:
        return list(self._tools)

    def is_terminal(self, name: str) -> bool:
        """Tools may set `terminal = True`: once one succeeds, the agent loop stops."""
        return bool(getattr(self._tools.get(name), "terminal", False))

    def specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name=tool.name,
                description=tool.description,
                parameters=_clean_schema(tool.input_model.model_json_schema()),
            )
            for tool in self._tools.values()
        ]

    async def execute(self, call: ToolCall, ctx: ToolContext) -> ToolResult:
        tool = self._tools.get(call.name)
        if tool is None:
            logger.warning("unknown tool", extra={"tool": call.name[:64]})
            return {"error": "unknown_tool", "available": self.names}
        try:
            args = tool.input_model.model_validate(call.arguments)
        except ValidationError as exc:
            logger.info("tool arguments rejected", extra={"tool": tool.name})
            return {"error": "invalid_arguments", "details": _short_errors(exc)}
        try:
            result = await tool.run(args, ctx)
        except Exception:
            # Details stay in our logs; the model only learns that the lookup failed.
            logger.exception("tool failed", extra={"tool": tool.name})
            return {"error": "tool_failed"}
        logger.info("tool ok", extra={"tool": tool.name})
        return result


def _clean_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Drop Pydantic's auto-generated "title" keys: noise for the model, tokens for us."""
    cleaned = {k: v for k, v in schema.items() if k != "title"}
    if isinstance(cleaned.get("properties"), dict):
        cleaned["properties"] = {
            name: {k: v for k, v in prop.items() if k != "title"}
            for name, prop in cleaned["properties"].items()
        }
    return cleaned


def _short_errors(exc: ValidationError) -> list[str]:
    """Readable, bounded messages without echoing the (untrusted) input values."""
    return [
        f"{'.'.join(str(p) for p in err['loc']) or 'arguments'}: {err['msg']}"
        for err in exc.errors(include_input=False)[:5]
    ]
