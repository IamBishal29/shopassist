"""create_handoff: the model's way to say "the customer wants a person".

It takes no arguments on purpose: nothing the model writes is stored. The tool only
signals intent; AnswerService opens exactly one ticket and replies with a fixed message.
"""

from typing import ClassVar

from pydantic import BaseModel, ConfigDict

from app.tools.base import ToolContext, ToolResult


class CreateHandoffInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateHandoffTool:
    name: ClassVar[str] = "create_handoff"
    description: ClassVar[str] = (
        "Hand the conversation to a human support agent. Use it only when the customer "
        "explicitly asks to talk to a person, a human or an agent. Takes no arguments."
    )
    input_model: ClassVar[type[BaseModel]] = CreateHandoffInput
    terminal: ClassVar[bool] = True  # the agent loop stops after this tool succeeds

    async def run(self, args: CreateHandoffInput, ctx: ToolContext) -> ToolResult:
        return {"status": "handoff_requested"}
