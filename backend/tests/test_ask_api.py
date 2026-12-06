from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI

from app.api.ask import get_answer_service
from app.llm import ChatResponse, FakeLLMClient
from app.llm.errors import LLMHTTPError
from app.main import create_app
from app.services.answering import AnswerService
from tests.test_answering import SOURCES, StubRetriever


class DownLLM(FakeLLMClient):
    async def chat(self, *args: object, **kwargs: object) -> ChatResponse:
        raise LLMHTTPError(503, "down")


def make_app(service: AnswerService) -> FastAPI:
    app = create_app()
    app.dependency_overrides[get_answer_service] = lambda: service
    return app


@pytest.fixture
async def client() -> AsyncIterator[httpx.AsyncClient]:
    llm = FakeLLMClient([ChatResponse(content="Returns within 30 days [1].")])
    app = make_app(AnswerService(StubRetriever(SOURCES), llm))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        yield client


async def test_ask_returns_answer_with_citations(client: httpx.AsyncClient) -> None:
    response = await client.post("/ask", json={"question": "How long can I return items?"})

    assert response.status_code == 200
    body = response.json()
    assert body["refused"] is False
    assert body["answer"] == "Returns within 30 days [1]."
    assert body["citations"] == [
        {"number": 1, "document_id": 1, "document_name": "returns.md", "chunk_id": 10}
    ]


@pytest.mark.parametrize("question", ["", "   ", "x" * 1001])
async def test_ask_validates_the_question(client: httpx.AsyncClient, question: str) -> None:
    assert (await client.post("/ask", json={"question": question})).status_code == 422


async def test_ask_returns_502_when_the_llm_fails() -> None:
    app = make_app(AnswerService(StubRetriever(SOURCES), DownLLM()))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.post("/ask", json={"question": "Refund time?"})

    assert response.status_code == 502
