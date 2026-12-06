"""The tool-calling agent loop: model -> tools -> model, until an answer or the step limit.

Hand-written on purpose (ADR 0002): every message is visible and testable. The loop knows
nothing about retrieval, prompts or citations; it only chats, runs tools and stops.
"""

import json
import logging
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.llm.base import ChatMessage, LLMClient
from app.tools.base import ToolContext, ToolRegistry, ToolResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ToolOutcome:
    name: str
    result: ToolResult

    @property
    def ok(self) -> bool:
        return "error" not in self.result


@dataclass
class AgentRun:
    stopped: Literal["answer", "max_steps", "terminal_tool"]
    final_text: str
    steps: int
    messages: list[ChatMessage]
    tool_outcomes: list[ToolOutcome] = field(default_factory=list)


async def run_agent(
    llm: LLMClient,
    registry: ToolRegistry,
    ctx: ToolContext,
    messages: Sequence[ChatMessage],
    *,
    max_steps: int,
    max_calls_per_step: int,
) -> AgentRun:
    history = list(messages)
    outcomes: list[ToolOutcome] = []
    specs = registry.specs()

    for step in range(1, max_steps + 1):
        response = await llm.chat(history, tools=specs)
        if not response.tool_calls:
            return AgentRun("answer", response.content.strip(), step, history, outcomes)

        calls = response.tool_calls[:max_calls_per_step]  # no unbounded fan-out
        history.append(ChatMessage(role="assistant", content=response.content, tool_calls=calls))
        for call in calls:
            result = await registry.execute(call, ctx)  # never raises (see ToolRegistry)
            outcomes.append(ToolOutcome(call.name, result))
            history.append(
                ChatMessage(role="tool", tool_call_id=call.id, content=json.dumps(result))
            )
            logger.info(
                "agent tool step",
                extra={"step": step, "tool": call.name, "error": result.get("error")},
            )
        if any(o.ok and registry.is_terminal(o.name) for o in outcomes):
            return AgentRun("terminal_tool", "", step, history, outcomes)

    logger.warning("agent hit max steps", extra={"max_steps": max_steps})
    return AgentRun("max_steps", "", max_steps, history, outcomes)
