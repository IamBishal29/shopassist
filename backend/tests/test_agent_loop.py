import json
from typing import Any, ClassVar

import pytest
from pydantic import BaseModel, ConfigDict

from app.llm import ChatMessage, ChatResponse, FakeLLMClient, ToolCall
from app.services.agent import AgentRun, run_agent
from app.tools import ToolContext, ToolRegistry

CTX = ToolContext(session=None)  # type: ignore[arg-type]  # stub tool needs no DB
START = [ChatMessage(role="system", content="rules"), ChatMessage(role="user", content="q")]


class LookupInput(BaseModel):
    order_id: int


class HandoffInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LookupTool:
    name: ClassVar[str] = "lookup"
    description: ClassVar[str] = "look up an order"
    input_model: ClassVar[type[BaseModel]] = LookupInput

    def __init__(self) -> None:
        self.seen: list[int] = []

    async def run(self, args: LookupInput, ctx: ToolContext) -> dict[str, Any]:
        self.seen.append(args.order_id)
        return {"order_id": args.order_id, "status": "shipped"}


class StopTool:
    name: ClassVar[str] = "stop"
    description: ClassVar[str] = "hand off"
    input_model: ClassVar[type[BaseModel]] = HandoffInput
    terminal: ClassVar[bool] = True

    async def run(self, args: HandoffInput, ctx: ToolContext) -> dict[str, Any]:
        return {"status": "handoff_requested"}


def tool_call(call_id: str, **arguments: Any) -> ChatResponse:
    return ChatResponse(tool_calls=[ToolCall(id=call_id, name="lookup", arguments=arguments)])


async def run(
    llm: FakeLLMClient, tool: LookupTool, max_steps: int = 4, per_step: int = 3
) -> AgentRun:
    registry = ToolRegistry([tool])
    return await run_agent(
        llm, registry, CTX, START, max_steps=max_steps, max_calls_per_step=per_step
    )


async def test_direct_answer_takes_one_step_and_offers_tools() -> None:
    llm = FakeLLMClient([ChatResponse(content="  Returns within 30 days [1]. ")])

    result = await run(llm, LookupTool())

    assert (result.stopped, result.steps) == ("answer", 1)
    assert result.final_text == "Returns within 30 days [1]."
    assert llm.tools_offered == [["lookup"]]


async def test_tool_call_result_is_fed_back_then_model_answers() -> None:
    tool = LookupTool()
    llm = FakeLLMClient(
        [tool_call("c1", order_id=1042), ChatResponse(content="Order 1042 has shipped.")]
    )

    result = await run(llm, tool)

    assert (result.stopped, result.steps, tool.seen) == ("answer", 2, [1042])
    second_call = llm.calls[1]
    assistant, tool_message = second_call[-2], second_call[-1]
    assert assistant.role == "assistant" and assistant.tool_calls[0].id == "c1"
    assert tool_message.role == "tool" and tool_message.tool_call_id == "c1"
    assert json.loads(tool_message.content) == {"order_id": 1042, "status": "shipped"}
    assert [o.ok for o in result.tool_outcomes] == [True]


async def test_invalid_arguments_go_back_to_the_model_as_an_error_result() -> None:
    tool = LookupTool()
    llm = FakeLLMClient(
        [
            tool_call("c1", order_id="soon"),
            tool_call("c2", order_id=1042),
            ChatResponse(content="Order 1042 has shipped."),
        ]
    )

    result = await run(llm, tool)

    first_result = json.loads(llm.calls[1][-1].content)
    assert first_result["error"] == "invalid_arguments"
    assert tool.seen == [1042]  # the tool never ran with bad input
    assert [o.ok for o in result.tool_outcomes] == [False, True]
    assert result.stopped == "answer"


async def test_unknown_tool_is_reported_to_the_model() -> None:
    llm = FakeLLMClient(
        [
            ChatResponse(tool_calls=[ToolCall(id="c1", name="refund_everyone")]),
            ChatResponse(content="NO_ANSWER"),
        ]
    )

    result = await run(llm, LookupTool())

    assert json.loads(llm.calls[1][-1].content)["error"] == "unknown_tool"
    assert result.final_text == "NO_ANSWER"


async def test_stops_after_max_steps_when_the_model_keeps_calling_tools() -> None:
    tool = LookupTool()
    llm = FakeLLMClient([tool_call(f"c{i}", order_id=1000 + i) for i in range(10)])

    result = await run(llm, tool, max_steps=3)

    assert (result.stopped, result.steps, result.final_text) == ("max_steps", 3, "")
    assert len(llm.calls) == 3  # exactly max_steps model calls, then stop
    assert len(tool.seen) == 3


async def test_caps_tool_calls_per_step() -> None:
    tool = LookupTool()
    many = ChatResponse(
        tool_calls=[
            ToolCall(id=f"c{i}", name="lookup", arguments={"order_id": i}) for i in range(8)
        ]
    )
    llm = FakeLLMClient([many, ChatResponse(content="done")])

    result = await run(llm, tool, per_step=2)

    assert tool.seen == [0, 1]
    assert len(result.messages[-1].content) > 0 and len(llm.calls[1]) == len(START) + 1 + 2


@pytest.mark.parametrize("max_steps", [1, 2])
async def test_input_messages_are_not_mutated(max_steps: int) -> None:
    start = list(START)
    llm = FakeLLMClient([tool_call("c1", order_id=1), ChatResponse(content="ok")])

    await run_agent(
        llm, ToolRegistry([LookupTool()]), CTX, start, max_steps=max_steps, max_calls_per_step=3
    )

    assert start == START


async def test_terminal_tool_ends_the_loop_without_another_model_call() -> None:
    llm = FakeLLMClient([ChatResponse(tool_calls=[ToolCall(id="c1", name="stop")])])

    result = await run_agent(
        llm, ToolRegistry([LookupTool(), StopTool()]), CTX, START, max_steps=4, max_calls_per_step=3
    )

    assert (result.stopped, result.steps, len(llm.calls)) == ("terminal_tool", 1, 1)


async def test_failed_terminal_tool_does_not_end_the_loop() -> None:
    llm = FakeLLMClient(
        [
            ChatResponse(tool_calls=[ToolCall(id="c1", name="stop", arguments={"why": "x"})]),
            ChatResponse(content="NO_ANSWER"),
        ]
    )

    result = await run_agent(
        llm, ToolRegistry([StopTool()]), CTX, START, max_steps=4, max_calls_per_step=3
    )

    assert result.stopped == "answer" and len(llm.calls) == 2
