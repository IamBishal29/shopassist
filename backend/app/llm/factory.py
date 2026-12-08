"""The one place that decides which LLM provider the app uses."""

from app.core.config import Settings
from app.llm.base import LLMClient
from app.llm.errors import LLMError
from app.llm.gemini import GeminiClient
from app.llm.tracing import TracingLLMClient, build_langfuse_tracer


class LLMNotConfiguredError(LLMError):
    pass


def get_llm_client(settings: Settings) -> LLMClient:
    if settings.gemini_api_key is None or not settings.gemini_api_key.get_secret_value().strip():
        raise LLMNotConfiguredError(
            "GEMINI_API_KEY is not set. Get a free key at https://aistudio.google.com "
            "and put it in backend/.env"
        )
    client = GeminiClient(
        api_key=settings.gemini_api_key.get_secret_value(),
        base_url=settings.gemini_base_url,
        chat_model=settings.gemini_chat_model,
        embedding_model=settings.gemini_embedding_model,
        timeout_seconds=settings.llm_timeout_seconds,
        max_retries=settings.llm_max_retries,
    )
    tracer = build_langfuse_tracer(settings)
    if tracer is None:
        return client  # tracing off: no wrapper, zero overhead
    return TracingLLMClient(
        client,
        tracer,
        chat_model=settings.gemini_chat_model,
        embedding_model=settings.gemini_embedding_model,
    )
