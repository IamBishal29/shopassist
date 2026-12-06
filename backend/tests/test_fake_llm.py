import pytest

from app.llm import ChatMessage, ChatResponse, FakeLLMClient, LLMClient
from app.llm.base import EMBEDDING_DIMENSIONS


async def test_fake_llm_replays_scripted_responses_and_records_calls() -> None:
    llm: LLMClient = FakeLLMClient([ChatResponse(content="hello there")])
    messages = [ChatMessage(role="user", content="hi")]

    response = await llm.chat(messages)

    assert response.content == "hello there"
    assert isinstance(llm, FakeLLMClient)
    assert llm.calls == [messages]


async def test_fake_llm_fails_loudly_when_script_runs_out() -> None:
    with pytest.raises(AssertionError):
        await FakeLLMClient().chat([ChatMessage(role="user", content="hi")])


async def test_fake_llm_embeddings_are_deterministic() -> None:
    llm = FakeLLMClient(embedding_dim=4)

    first, second, other = await llm.embed(["refund", "refund", "shipping"])

    assert first == second
    assert first != other
    assert len(first) == 4


async def test_fake_llm_embeddings_default_to_the_schema_dimension() -> None:
    (vector,) = await FakeLLMClient().embed(["refund"])

    assert len(vector) == EMBEDDING_DIMENSIONS
