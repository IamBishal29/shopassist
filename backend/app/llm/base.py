"""Provider-neutral LLM interface.

Everything outside `app/llm/` depends on `LLMClient` only, the way ASP.NET code depends on
an `ILlmClient` interface registered in DI. Swapping Gemini for another provider, or for
`FakeLLMClient` in tests, needs no change in services.
"""

from collections.abc import AsyncIterator, Sequence
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

# Schema contract: the chunks.embedding column is vector(EMBEDDING_DIMENSIONS).
# Changing it needs a migration and a re-embed of every chunk (see ADR 0003).
EMBEDDING_DIMENSIONS = 768


class ToolCall(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    # Opaque provider data that must be sent back unchanged with the tool result
    # (e.g. Gemini "thought signatures"). Only app/llm/ reads or writes it.
    provider_data: dict[str, Any] | None = None


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    tool_call_id: str | None = None


class ToolSpec(BaseModel):
    """A tool the model may call; `parameters` is a JSON schema (from a Pydantic model)."""

    name: str
    description: str
    parameters: dict[str, Any]


class Usage(BaseModel):
    prompt_tokens: int = 0
    completion_tokens: int = 0


class ChatResponse(BaseModel):
    content: str = ""
    tool_calls: list[ToolCall] = Field(default_factory=list)
    usage: Usage = Field(default_factory=Usage)


class LLMClient(Protocol):
    async def chat(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec] = ()
    ) -> ChatResponse:
        """One completion; the model either answers or asks for tool calls."""
        ...

    def stream(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        """Stream answer text token by token (used for the final, tool-free answer)."""
        ...

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one embedding vector per input text."""
        ...
