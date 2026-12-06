from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import FastAPI
from pydantic import SecretStr
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_llm
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.llm import FakeLLMClient
from app.llm.errors import LLMHTTPError
from app.main import create_app

ADMIN = {"X-Admin-Key": "test-admin-key"}
POLICY = b"# Returns\n\nReturn within 30 days.\n\n# Shipping\n\nDhaka: 1-2 days."


class FailingLLM(FakeLLMClient):
    async def embed(self, texts: object) -> list[list[float]]:
        raise LLMHTTPError(503, "down")


@pytest.fixture
def app(db_session: AsyncSession) -> FastAPI:
    app = create_app()
    app.state.llm = None  # lifespan is not run here; endpoints use the overrides below

    async def session_override() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_llm] = FakeLLMClient
    app.dependency_overrides[get_settings] = lambda: Settings(
        admin_key=SecretStr("test-admin-key"), max_upload_bytes=1024
    )
    return app


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    # Same event loop as the db_session fixture (TestClient would use another loop).
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


def upload(name: str, data: bytes) -> dict[str, tuple[str, bytes, str]]:
    return {"file": (name, data, "application/octet-stream")}


pytestmark = pytest.mark.db


@pytest.mark.parametrize("headers", [{}, {"X-Admin-Key": "wrong"}])
async def test_admin_endpoints_require_the_admin_key(
    client: httpx.AsyncClient, headers: dict[str, str]
) -> None:
    assert (await client.get("/admin/documents", headers=headers)).status_code == 401
    response = await client.post("/admin/documents", headers=headers, files=upload("a.md", POLICY))
    assert response.status_code == 401


async def test_upload_creates_then_reupload_returns_existing(client: httpx.AsyncClient) -> None:
    first = await client.post("/admin/documents", headers=ADMIN, files=upload("policy.md", POLICY))
    again = await client.post("/admin/documents", headers=ADMIN, files=upload("copy.md", POLICY))
    listed = await client.get("/admin/documents", headers=ADMIN)

    assert first.status_code == 201 and first.json()["created"] is True
    assert again.status_code == 200 and again.json()["created"] is False
    assert again.json()["document"]["id"] == first.json()["document"]["id"]
    assert [(d["name"], d["chunk_count"]) for d in listed.json()] == [
        ("policy.md", first.json()["document"]["chunk_count"])
    ]


@pytest.mark.parametrize(
    ("name", "data", "status"),
    [
        ("policy.md", b"x" * 1025, 413),
        ("policy.docx", POLICY, 422),
        ("empty.md", b"   ", 422),
        ("scan.pdf", b"not a pdf", 422),
    ],
)
async def test_upload_rejects_bad_files(
    client: httpx.AsyncClient, name: str, data: bytes, status: int
) -> None:
    response = await client.post("/admin/documents", headers=ADMIN, files=upload(name, data))

    assert response.status_code == status
    assert (await client.get("/admin/documents", headers=ADMIN)).json() == []


async def test_provider_failure_returns_502_and_saves_nothing(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    app.dependency_overrides[get_llm] = FailingLLM

    response = await client.post("/admin/documents", headers=ADMIN, files=upload("p.md", POLICY))

    assert response.status_code == 502
    assert "nothing was saved" in response.json()["detail"]
    assert (await client.get("/admin/documents", headers=ADMIN)).json() == []


async def test_upload_returns_503_when_llm_not_configured(
    app: FastAPI, client: httpx.AsyncClient
) -> None:
    del app.dependency_overrides[get_llm]  # real dependency; app.state.llm is None

    response = await client.post("/admin/documents", headers=ADMIN, files=upload("p.md", POLICY))

    assert response.status_code == 503
