import pytest
from pydantic import SecretStr

from app.core.config import Settings
from app.llm.factory import LLMNotConfiguredError, get_llm_client
from app.llm.gemini import GeminiClient


def test_factory_requires_api_key() -> None:
    with pytest.raises(LLMNotConfiguredError, match="GEMINI_API_KEY"):
        get_llm_client(Settings(gemini_api_key=None))
    with pytest.raises(LLMNotConfiguredError):
        get_llm_client(Settings(gemini_api_key=SecretStr("  ")))


def test_factory_builds_gemini_client_from_settings() -> None:
    settings = Settings(
        gemini_api_key=SecretStr("k"),
        gemini_chat_model="m",
        langfuse_public_key=None,  # tracing off, whatever backend/.env holds
        langfuse_secret_key=None,
    )
    client = get_llm_client(settings)

    assert isinstance(client, GeminiClient) and client.chat_model == "m"
