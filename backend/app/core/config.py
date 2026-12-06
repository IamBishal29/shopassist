"""Application settings, loaded from environment variables and `backend/.env`.

Validated once at startup: a missing or malformed value fails fast with a clear error
instead of surfacing later in the middle of a request.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["local", "test", "ci", "production"] = "local"
    log_level: str = "INFO"

    database_url: str = Field(
        default="postgresql+asyncpg://shopassist:shopassist@localhost:5432/shopassist",
        pattern=r"^postgresql\+asyncpg://",
        description="Async SQLAlchemy URL; must use the asyncpg driver.",
    )

    # Optional so tests and CI run without a key (they use FakeLLMClient); the app's
    # get_llm_client() fails fast with a clear message if it is missing.
    gemini_api_key: SecretStr | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai/"
    gemini_chat_model: str = "gemini-2.5-flash"
    gemini_embedding_model: str = "gemini-embedding-001"
    llm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    llm_max_retries: int = Field(default=3, ge=0, le=6)

    admin_key: SecretStr = SecretStr("change-me")


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings (one instance per process, like a singleton in DI)."""
    return Settings()
