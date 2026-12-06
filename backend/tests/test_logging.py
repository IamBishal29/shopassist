import json
import logging

import pytest

from app.core.logging import JsonFormatter, configure_logging, redact, request_id_var


@pytest.fixture(autouse=True)
def _json_logging() -> None:
    configure_logging("INFO")


def test_formatter_emits_one_json_line_with_request_id_and_extras(
    caplog: pytest.LogCaptureFixture,
) -> None:
    token = request_id_var.set("req-123")
    try:
        logging.getLogger("test").info("llm call", extra={"tokens": 42, "model": "fake"})
    finally:
        request_id_var.reset(token)

    line = JsonFormatter().format(caplog.records[-1])
    payload = json.loads(line)

    assert "\n" not in line
    assert payload["message"] == "llm call"
    assert payload["level"] == "INFO"
    assert payload["request_id"] == "req-123"
    assert payload["tokens"] == 42
    assert payload["model"] == "fake"


def test_formatter_includes_exception_and_survives_unserialisable_values(
    caplog: pytest.LogCaptureFixture,
) -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        logging.getLogger("test").exception("failed", extra={"obj": object()})

    payload = json.loads(JsonFormatter().format(caplog.records[-1]))

    assert "ValueError: boom" in payload["exception"]
    assert payload["request_id"] is None  # outside a request


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("mail me at jane.doe+shop@example.co.uk", "mail me at [email]"),
        ("call +880 1712-345678 now", "call [phone] now"),
        ("where is order #1042?", "where is order #1042?"),  # order ids stay useful
        ("line one\nline two", "line one line two"),
    ],
)
def test_redact_masks_personal_data(text: str, expected: str) -> None:
    assert redact(text) == expected


def test_redact_truncates_long_text() -> None:
    assert redact("x" * 100, max_chars=10) == "x" * 10 + "…"
