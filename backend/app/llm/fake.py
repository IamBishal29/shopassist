"""Deterministic in-memory LLM for tests: no network, no API key, no cost."""

import hashlib
from collections.abc import AsyncIterator, Sequence

from app.llm.base import EMBEDDING_DIMENSIONS, ChatMessage, ChatResponse, ToolSpec


class FakeLLMClient:
    """Replays scripted responses in order and records every call for assertions."""

    def __init__(
        self, responses: Sequence[ChatResponse] = (), embedding_dim: int = EMBEDDING_DIMENSIONS
    ) -> None:
        self._responses = list(responses)
        self.embedding_dim = embedding_dim
        self.calls: list[list[ChatMessage]] = []
        self.tools_offered: list[list[str]] = []  # tool names offered on each chat call

    async def chat(
        self, messages: Sequence[ChatMessage], tools: Sequence[ToolSpec] = ()
    ) -> ChatResponse:
        self.calls.append(list(messages))
        self.tools_offered.append([t.name for t in tools])
        if not self._responses:
            raise AssertionError("FakeLLMClient has no scripted response left")
        return self._responses.pop(0)

    async def stream(self, messages: Sequence[ChatMessage]) -> AsyncIterator[str]:
        response = await self.chat(messages)
        for word in response.content.split(" "):
            yield word + " "

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        # Same text -> same vector, so retrieval tests are repeatable.
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        # Stretch SHA-256 output to any length: hash "text:0", "text:1", ... and concatenate.
        values: list[float] = []
        block = 0
        while len(values) < self.embedding_dim:
            digest = hashlib.sha256(f"{text}:{block}".encode()).digest()
            values.extend(byte / 255 for byte in digest)
            block += 1
        return values[: self.embedding_dim]
