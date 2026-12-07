"""Chat sessions: load a short history window, answer, store the turn.

The model is stateless; chat memory lives in our database. Only a window of recent
messages is sent each turn, to bound tokens (cost, latency, free-tier limits) and to keep
old turns from distracting the model.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import redact
from app.db.repositories import ConversationRepository, MessageOut
from app.llm.base import ChatMessage
from app.services.answering import Answer, AnswerService

MESSAGE_MAX_CHARS = 1000  # matches the API limit; redact() would truncate beyond it


class ConversationNotFoundError(Exception):
    pass


class ChatReply(Answer):
    conversation_id: UUID


def window_history(
    messages: Sequence[MessageOut], *, max_messages: int, max_chars: int
) -> list[MessageOut]:
    """Keep the newest messages that fit both limits (chars ~ 4x tokens, a cheap proxy).

    Drops from the oldest end, and never starts on an assistant message: a reply without
    its question would confuse the model.
    """
    kept: list[MessageOut] = []
    total = 0
    for message in reversed(messages[-max_messages:] if max_messages else []):
        total += len(message.content)
        if total > max_chars:
            break
        kept.append(message)
    kept.reverse()
    while kept and kept[0].role == "assistant":
        kept.pop(0)
    return kept


class ChatService:
    def __init__(
        self,
        session: AsyncSession,
        answers: AnswerService,
        *,
        max_messages: int,
        max_chars: int,
    ) -> None:
        self._session = session
        self._repo = ConversationRepository(session)
        self._answers = answers
        self._max_messages = max_messages
        self._max_chars = max_chars

    async def reply(self, conversation_id: UUID | None, message: str) -> ChatReply:
        if conversation_id is None:
            conversation_id = await self._repo.create()
            recent: list[MessageOut] = []
        elif await self._repo.exists(conversation_id):
            recent = await self._repo.recent_messages(conversation_id, self._max_messages)
        else:
            raise ConversationNotFoundError(str(conversation_id))

        history = window_history(recent, max_messages=self._max_messages, max_chars=self._max_chars)
        answer = await self._answers.answer(
            message,
            history=[ChatMessage(role=m.role, content=m.content) for m in history],
            conversation_id=conversation_id,
        )
        # Stored only after a successful answer: an LLM failure leaves no half turn behind.
        await self._repo.add_message(
            conversation_id, "user", redact(message, max_chars=MESSAGE_MAX_CHARS)
        )
        await self._repo.add_message(conversation_id, "assistant", answer.answer, answer.kind)
        await self._session.commit()
        return ChatReply(**answer.model_dump(), conversation_id=conversation_id)
