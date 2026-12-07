from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.ask import get_answer_service
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.llm.errors import LLMError
from app.services.answering import AnswerService
from app.services.chat import MESSAGE_MAX_CHARS, ChatReply, ChatService, ConversationNotFoundError

router = APIRouter(tags=["chat"])


class ChatRequest(BaseModel):
    conversation_id: UUID | None = None  # omit to start a new conversation
    message: str = Field(min_length=1, max_length=MESSAGE_MAX_CHARS)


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
    if not body.message.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "message is empty")
    try:
        return await service.reply(body.conversation_id, body.message)
    except ConversationNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "conversation not found") from exc
    except LLMError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "the assistant is unavailable, please try again"
        ) from exc
