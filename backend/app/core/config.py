"""Application settings, loaded from environment variables and `backend/.env`.

Validated once at startup: a missing or malformed value fails fast with a clear error
instead of surfacing later in the middle of a request.
"""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ADMIN_KEY = "change-me"
ENV_FILE = Path(__file__).resolve().parents[2] / ".env"  # backend/.env


class Settings(BaseSettings):
    # backend/.env by absolute path: works from any working directory (e.g. evals run from
    # the repo root). Real environment variables still win over the file.
    model_config = SettingsConfigDict(env_file=ENV_FILE, env_file_encoding="utf-8", extra="ignore")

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
    gemini_chat_model: str = "gemini-3.5-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    llm_timeout_seconds: float = Field(default=30.0, gt=0, le=120)
    llm_max_retries: int = Field(default=3, ge=0, le=6)

    # Langfuse tracing: on only when both keys are set; otherwise the LLM client is not
    # wrapped at all (no-op). Free Hobby tier on Langfuse Cloud; redacted text only.
    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_base_url: str = "https://cloud.langfuse.com"

    admin_key: SecretStr = SecretStr(DEFAULT_ADMIN_KEY)

    # Ingestion limits: protect memory and the free-tier embedding quota.
    max_upload_bytes: int = Field(default=5 * 1024 * 1024, gt=0)
    max_chunks_per_document: int = Field(default=200, gt=0)

    # Retrieval: k nearest chunks, then drop those below min cosine similarity.
    # min_score is calibrated for gemini-embedding-001 @ 768 dims with
    # scripts/calibrate_retrieval.py; re-run it if the model or dimension changes.
    retrieval_top_k: int = Field(default=4, ge=1, le=20)
    retrieval_min_score: float = Field(default=0.61, ge=0, le=1)

    # Agent loop: hard limits so a confused model cannot loop or fan out forever.
    agent_max_steps: int = Field(default=4, ge=1, le=10)
    agent_max_tool_calls_per_step: int = Field(default=3, ge=1, le=10)

    # Chat memory: the last N messages, then oldest dropped until under the char budget
    # (~4 chars per token, so 4000 chars is about 1000 tokens of history per turn).
    chat_history_max_messages: int = Field(default=6, ge=0, le=20)
    chat_history_max_chars: int = Field(default=4000, ge=0, le=20000)

    @model_validator(mode="after")
    def _no_default_secrets_in_production(self) -> Self:
        if self.app_env == "production" and self.admin_key.get_secret_value() in {
            DEFAULT_ADMIN_KEY,
            "",
        }:
            raise ValueError("ADMIN_KEY must be set to a strong secret in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return the cached settings (one instance per process, like a singleton in DI)."""
    return Settings()
