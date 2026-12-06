from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_llm, require_admin
from app.core.config import Settings, get_settings
from app.db.repositories import DocumentOut, DocumentRepository
from app.db.session import get_session
from app.llm.base import LLMClient
from app.llm.errors import LLMError
from app.services.extraction import ExtractionError
from app.services.ingestion import IngestionService

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])

SessionDep = Annotated[AsyncSession, Depends(get_session)]


class UploadResponse(BaseModel):
    document: DocumentOut
    created: bool


@router.post(
    "/documents",
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "Same file already stored; nothing changed"}},
)
async def upload_document(
    file: UploadFile,
    response: Response,
    session: SessionDep,
    llm: Annotated[LLMClient, Depends(get_llm)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> UploadResponse:
    # Read at most limit + 1 bytes: enough to detect "too large" without buffering it all.
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"file is larger than {settings.max_upload_bytes // (1024 * 1024)} MB",
        )
    service = IngestionService(session, llm, max_chunks=settings.max_chunks_per_document)
    try:
        result = await service.ingest(file.filename or "untitled", data)
    except ExtractionError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(
            status.HTTP_502_BAD_GATEWAY, "embedding provider failed; nothing was saved, try again"
        ) from exc
    if not result.created:
        response.status_code = status.HTTP_200_OK
    return UploadResponse(document=result.document, created=result.created)


@router.get("/documents")
async def list_documents(session: SessionDep) -> list[DocumentOut]:
    return await DocumentRepository(session).list_documents()
