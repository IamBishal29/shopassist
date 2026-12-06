"""Smoke-test the real LLM: `uv run python -m app.llm.check`.

Sends one tiny chat prompt and one embedding. Costs a few tokens of free-tier quota.
Never prints the API key.
"""

import asyncio
import sys

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.llm.base import ChatMessage
from app.llm.errors import LLMError
from app.llm.factory import get_llm_client
from app.llm.gemini import GeminiClient
from app.prompts import load_prompt


async def main() -> int:
    settings = get_settings()
    configure_logging("WARNING")  # keep the output readable; retries still show
    try:
        client = get_llm_client(settings)
    except LLMError as exc:
        print(f"[config] {exc}", file=sys.stderr)
        return 2
    try:
        reply = await client.chat([ChatMessage(role="user", content=load_prompt("llm_check_v1"))])
        vectors = await client.embed(["Where is my order #1042?"])
    except LLMError as exc:
        print(f"[llm] {exc}", file=sys.stderr)
        return 1
    finally:
        if isinstance(client, GeminiClient):
            await client.aclose()
    print(f"chat  model={settings.gemini_chat_model} reply={reply.content.strip()!r}")
    usage = reply.usage
    print(f"      tokens prompt={usage.prompt_tokens} completion={usage.completion_tokens}")
    print(f"embed model={settings.gemini_embedding_model} dimensions={len(vectors[0])} (ok)")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
