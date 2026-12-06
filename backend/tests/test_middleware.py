import json
import logging
import re

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.logging import JsonFormatter, redact
from app.main import create_app

SECRET_EMAIL = "jane.doe@example.com"


@pytest.fixture
def app() -> FastAPI:
    app = create_app()

    @app.post("/_test/echo")
    async def echo(body: dict[str, str]) -> dict[str, int]:
        message = body["message"]
        logging.getLogger("app.chat").info(
            "user message", extra={"preview": redact(message), "chars": len(message)}
        )
        return {"chars": len(message)}

    return app


def _json_lines(caplog: pytest.LogCaptureFixture) -> list[dict[str, object]]:
    formatter = JsonFormatter()
    return [json.loads(formatter.format(r)) for r in caplog.records]


def test_generates_request_id_and_returns_it(app: FastAPI) -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_propagates_a_safe_incoming_request_id(app: FastAPI) -> None:
    with TestClient(app) as client:
        response = client.get("/health", headers={"X-Request-ID": "gateway-abc.1"})

    assert response.headers["X-Request-ID"] == "gateway-abc.1"


@pytest.mark.parametrize("bad", ["a" * 65, 'x"}{"level":"CRITICAL', "has space"])
def test_replaces_unsafe_incoming_request_id(app: FastAPI, bad: str) -> None:
    with TestClient(app) as client:
        response = client.get("/health", headers={"X-Request-ID": bad})

    assert response.headers["X-Request-ID"] != bad
    assert re.fullmatch(r"[0-9a-f]{32}", response.headers["X-Request-ID"])


def test_access_log_has_request_fields_but_no_query_string(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO), TestClient(app) as client:
        response = client.get("/health?email=jane.doe@example.com")

    access = [line for line in _json_lines(caplog) if line["logger"] == "app.access"]
    assert len(access) == 1
    entry = access[0]
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert entry["method"] == "GET"
    assert entry["path"] == "/health"
    assert entry["status"] == 200
    assert isinstance(entry["latency_ms"], float)
    assert SECRET_EMAIL not in json.dumps(entry)


def test_handler_logs_share_the_request_id_and_never_the_full_message(
    app: FastAPI, caplog: pytest.LogCaptureFixture
) -> None:
    message = f"Hi, I am Jane, email {SECRET_EMAIL}, my parcel never arrived " * 3

    with caplog.at_level(logging.INFO), TestClient(app) as client:
        response = client.post("/_test/echo", json={"message": message})

    lines = _json_lines(caplog)
    request_id = response.headers["X-Request-ID"]
    chat = next(line for line in lines if line["logger"] == "app.chat")
    assert chat["request_id"] == request_id
    assert chat["chars"] == len(message)
    everything = "\n".join(json.dumps(line) for line in lines)
    assert SECRET_EMAIL not in everything
    assert message not in everything
