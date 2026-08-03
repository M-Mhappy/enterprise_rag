from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile, status

from app.api.deps import AdminUserDep, SessionDep
from app.repositories.conversations import get_conversation_for_admin, list_conversations_for_admin
from app.repositories.documents import list_documents
from app.repositories.messages import list_messages_for_conversation
from app.repositories.rag_logs import get_retrieval_stats, list_retrieval_logs, list_top_documents
from app.repositories.system_prompt import get_system_prompt
from app.repositories.token_usage import get_token_usage_summary, list_token_usage_logs
from app.schemas.admin import (
    AdminConversationDetailResponse,
    AdminConversationRead,
    AdminConversationsResponse,
    AdminMessageRead,
    RetrievalLogRead,
    RetrievalLogsResponse,
    RetrievalStatsResponse,
    SystemPromptRead,
    SystemPromptUpdate,
    SystemPromptUpdateResponse,
    TokenUsageLogRead,
    TokenUsageLogsResponse,
    TokenUsageResponse,
    TopDocumentRead,
)
from app.schemas.document import DocumentRead, DocumentUploadResponse
from app.services.document_ingestion import DocumentIngestionError, delete_document, ingest_document
from app.services.embedding import EmbeddingError
from app.services.prompt_config import update_cached_system_prompt


router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/documents", response_model=DocumentUploadResponse)
async def upload_document(
    session: SessionDep,
    current_user: AdminUserDep,
    file: UploadFile = File(...),
) -> DocumentUploadResponse:
    try:
        document, provider = await ingest_document(session, file=file, uploaded_by=current_user.id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except EmbeddingError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    except DocumentIngestionError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return DocumentUploadResponse(
        doc_id=document.id,
        filename=document.original_filename,
        chunk_count=document.chunk_count,
        embedding_provider=provider,
    )


@router.get("/documents", response_model=list[DocumentRead])
async def read_documents(session: SessionDep, _: AdminUserDep) -> list[DocumentRead]:
    documents = await list_documents(session)
    return [DocumentRead.model_validate(document) for document in documents]


@router.delete("/documents/{doc_id}")
async def remove_document(doc_id: int, session: SessionDep, _: AdminUserDep) -> dict[str, str]:
    document = await delete_document(session, doc_id=doc_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")
    return {"status": "deleted"}


@router.get("/system-prompt", response_model=SystemPromptRead)
async def read_system_prompt(session: SessionDep, _: AdminUserDep) -> SystemPromptRead:
    prompt = await get_system_prompt(session)
    return SystemPromptRead(
        prompt_text=prompt.prompt_text,
        version=prompt.version,
        updated_by=prompt.updated_by,
        updated_at=prompt.updated_at,
    )


@router.put("/system-prompt", response_model=SystemPromptUpdateResponse)
async def update_system_prompt(
    payload: SystemPromptUpdate,
    session: SessionDep,
    current_user: AdminUserDep,
) -> SystemPromptUpdateResponse:
    prompt = await update_cached_system_prompt(
        session,
        prompt_text=payload.prompt_text,
        updated_by=current_user.id,
    )
    return SystemPromptUpdateResponse(status="updated", version=prompt.version)


@router.get("/conversations", response_model=AdminConversationsResponse)
async def read_admin_conversations(
    session: SessionDep,
    _: AdminUserDep,
    user_id: int | None = Query(default=None, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> AdminConversationsResponse:
    rows, total = await list_conversations_for_admin(
        session,
        limit=limit,
        offset=offset,
        user_id=user_id,
    )
    return AdminConversationsResponse(
        conversations=[_admin_conversation_read(conversation, user) for conversation, user in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/conversations/{conversation_id}", response_model=AdminConversationDetailResponse)
async def read_admin_conversation_detail(
    conversation_id: int,
    session: SessionDep,
    _: AdminUserDep,
) -> AdminConversationDetailResponse:
    row = await get_conversation_for_admin(session, conversation_id=conversation_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")
    conversation, user = row
    messages = await list_messages_for_conversation(session, conversation_id=conversation_id)
    return AdminConversationDetailResponse(
        conversation=_admin_conversation_read(conversation, user),
        messages=[
            AdminMessageRead(
                id=message.id,
                role=message.role,
                content=message.content,
                citations=message.citations,
                input_tokens=message.input_tokens,
                output_tokens=message.output_tokens,
                created_at=message.created_at,
            )
            for message in messages
        ],
    )


@router.get("/retrieval-logs", response_model=RetrievalLogsResponse)
async def read_retrieval_logs(
    session: SessionDep,
    _: AdminUserDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    start_date: date | None = None,
    end_date: date | None = None,
    user_id: int | None = Query(default=None, ge=1),
    min_score: float | None = Query(default=None, ge=0.0, le=1.0),
    only_zero_hits: bool = False,
) -> RetrievalLogsResponse:
    start_at, end_at = _date_range(start_date, end_date)
    logs, total = await list_retrieval_logs(
        session,
        limit=page_size,
        offset=(page - 1) * page_size,
        start_at=start_at,
        end_at=end_at,
        user_id=user_id,
        min_score=min_score,
        only_zero_hits=only_zero_hits,
    )
    return RetrievalLogsResponse(
        logs=[_retrieval_log_read(log) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/retrieval-stats", response_model=RetrievalStatsResponse)
async def read_retrieval_stats(
    session: SessionDep,
    _: AdminUserDep,
    days: int = Query(default=7, ge=1, le=90),
) -> RetrievalStatsResponse:
    start_at = datetime.now(UTC) - timedelta(days=days)
    stats = await get_retrieval_stats(session, start_at=start_at)
    total_queries = stats["total_queries"]
    zero_hit_count = stats["zero_hit_count"]
    return RetrievalStatsResponse(
        days=days,
        total_queries=total_queries,
        zero_hit_count=zero_hit_count,
        zero_hit_rate=round(zero_hit_count / total_queries, 4) if total_queries else 0.0,
        avg_top1_score=stats["avg_top1_score"],
        avg_embedding_latency_ms=stats["avg_embedding_latency_ms"],
        avg_retrieval_latency_ms=stats["avg_retrieval_latency_ms"],
        avg_total_latency_ms=stats["avg_total_latency_ms"],
        top_documents=[TopDocumentRead(**item) for item in stats["top_documents"]],
    )


@router.get("/top-documents", response_model=list[TopDocumentRead])
async def read_top_documents(
    session: SessionDep,
    _: AdminUserDep,
    limit: int = Query(default=10, ge=1, le=50),
    days: int = Query(default=30, ge=1, le=90),
) -> list[TopDocumentRead]:
    start_at = datetime.now(UTC) - timedelta(days=days)
    documents = await list_top_documents(session, limit=limit, start_at=start_at)
    return [TopDocumentRead(**item) for item in documents]


@router.get("/tokens", response_model=TokenUsageResponse)
async def read_token_usage(
    session: SessionDep,
    _: AdminUserDep,
    start_date: date | None = None,
    end_date: date | None = None,
) -> TokenUsageResponse:
    start_at, end_at = _date_range(start_date, end_date)
    summary = await get_token_usage_summary(session, start_at=start_at, end_at=end_at)
    return TokenUsageResponse(start_date=start_date, end_date=end_date, **summary)


@router.get("/token-usage-logs", response_model=TokenUsageLogsResponse)
async def read_token_usage_logs(
    session: SessionDep,
    _: AdminUserDep,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    start_date: date | None = None,
    end_date: date | None = None,
    user_id: int | None = Query(default=None, ge=1),
) -> TokenUsageLogsResponse:
    start_at, end_at = _date_range(start_date, end_date)
    logs, total = await list_token_usage_logs(
        session,
        limit=page_size,
        offset=(page - 1) * page_size,
        start_at=start_at,
        end_at=end_at,
        user_id=user_id,
    )
    return TokenUsageLogsResponse(
        logs=[_token_usage_log_read(log) for log in logs],
        total=total,
        page=page,
        page_size=page_size,
    )


def _date_range(start_date: date | None, end_date: date | None) -> tuple[datetime | None, datetime | None]:
    if start_date and end_date and end_date < start_date:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="end_date must be after start_date")
    start_at = datetime.combine(start_date, time.min, tzinfo=UTC) if start_date else None
    end_at = datetime.combine(end_date + timedelta(days=1), time.min, tzinfo=UTC) if end_date else None
    return start_at, end_at


def _admin_conversation_read(conversation, user) -> AdminConversationRead:
    return AdminConversationRead(
        id=conversation.id,
        user_id=conversation.user_id,
        user_email=user.email,
        user_full_name=user.full_name,
        title=conversation.title,
        created_at=conversation.created_at,
        updated_at=conversation.updated_at,
    )


def _retrieval_log_read(log) -> RetrievalLogRead:
    return RetrievalLogRead(
        id=log.id,
        conversation_id=log.conversation_id,
        message_id=log.message_id,
        user_id=log.user_id,
        query_text=log.query_text,
        retrieved_chunks=log.retrieved_chunks,
        hit_count=log.hit_count,
        top1_score=_float_or_none(log.top1_score),
        avg_score=_float_or_none(log.avg_score),
        score_threshold=float(log.score_threshold),
        is_zero_hit=log.is_zero_hit,
        embedding_latency_ms=log.embedding_latency_ms,
        retrieval_latency_ms=log.retrieval_latency_ms,
        created_at=log.created_at,
    )


def _token_usage_log_read(log) -> TokenUsageLogRead:
    return TokenUsageLogRead(
        id=log.id,
        user_id=log.user_id,
        conversation_id=log.conversation_id,
        message_id=log.message_id,
        provider=log.provider,
        model_name=log.model_name,
        call_type=log.call_type,
        input_tokens=log.input_tokens,
        output_tokens=log.output_tokens,
        total_tokens=log.input_tokens + log.output_tokens,
        estimated_cost=_float_or_none(log.estimated_cost),
        metadata=log.metadata_json,
        created_at=log.created_at,
    )


def _float_or_none(value: Decimal | None) -> float | None:
    if value is None:
        return None
    return float(value)
