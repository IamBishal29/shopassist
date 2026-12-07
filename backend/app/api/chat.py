import logging
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ask import get_answer_service
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.llm.errors import LLMError
from app.services.answering import AnswerService
from app.services.chat import (
    MESSAGE_MAX_CHARS,
    ChatReply,
    ChatService,
    ConversationNotFoundError,
    answer_events,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    conversation_id: UUID | None = None  # omit to start a new conversation
    message: str = Field(min_length=1, max_length=MESSAGE_MAX_CHARS)

    @field_validator("message")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        # In the model, not the handler: a stream cannot return 422 once it has started.
        if not value.strip():
            raise ValueError("message is empty")
        return value


def get_chat_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    answers: Annotated[AnswerService, Depends(get_answer_service)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatService:
    return ChatService(
        session,
        answers,
        max_messages=settings.chat_history_max_messages,
        max_chars=settings.chat_history_max_chars,
    )


@router.post("/chat")
async def chat(
    body: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)]
) -> ChatReply:
    """Start or continue a conversation; recent messages are context for this turn."""
    try:
        return await service.reply(body.conversation_id, body.message)
    except ConversationNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "conversation not found") from exc
    except LLMError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "the assistant is unavailable, please try again"
        ) from exc


@router.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(
    body: ChatRequest, service: Annotated[ChatService, Depends(get_chat_service)]
) -> AsyncIterator[ServerSentEvent]:
    """Like /chat, as Server-Sent Events: token*, citation*, handoff?, then done (or error).

    The answer is verified and stored first, then streamed. After the 200 headers are
    sent a status code can no longer change, so failures become an `error` event. A client
    that disconnects cancels this generator: before the commit nothing is stored.
    """
    try:
        reply = await service.reply(body.conversation_id, body.message)
    except ConversationNotFoundError:
        yield _error("conversation_not_found", "conversation not found")
        return
    except LLMError:
        yield _error("llm_unavailable", "the assistant is unavailable, please try again")
        return
    except Exception:
        logger.exception("chat stream failed")
        yield _error("internal", "something went wrong, please try again")
        return
    for event, data in answer_events(reply):
        yield ServerSentEvent(event=event, data=data)


def _error(code: str, message: str) -> ServerSentEvent:
    return ServerSentEvent(event="error", data={"code": code, "message": message})
