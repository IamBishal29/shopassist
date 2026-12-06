from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_llm
from app.core.config import Settings, get_settings
from app.db.session import get_session
from app.llm.base import LLMClient
from app.llm.errors import LLMError
from app.services.answering import Answer, AnswerService
from app.services.handoff import HandoffService
from app.services.retrieval import Retriever
from app.tools import ToolContext, default_registry

router = APIRouter(tags=["ask"])


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)


def get_answer_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    llm: Annotated[LLMClient, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AnswerService:
    retriever = Retriever(
        session, llm, top_k=settings.retrieval_top_k, min_score=settings.retrieval_min_score
    )
    return AnswerService(
        retriever,
        llm,
        default_registry(),
        ToolContext(session=session),
        HandoffService(session),
        max_steps=settings.agent_max_steps,
        max_calls_per_step=settings.agent_max_tool_calls_per_step,
    )


@router.post("/ask")
async def ask(
    body: AskRequest, service: Annotated[AnswerService, Depends(get_answer_service)]
) -> Answer:
    """One-shot answer: policy questions with citations, order questions via tools."""
    if not body.question.strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "question is empty")
    try:
        return await service.answer(body.question)
    except LLMError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "the assistant is unavailable, please try again"
        ) from exc
