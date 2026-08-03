from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.message import MessageRole


class RetrievalLogRead(BaseModel):
    id: int
    conversation_id: int
    message_id: int | None
    user_id: int
    query_text: str
    retrieved_chunks: list[dict[str, Any]]
    hit_count: int
    top1_score: float | None
    avg_score: float | None
    score_threshold: float
    is_zero_hit: bool
    embedding_latency_ms: int | None
    retrieval_latency_ms: int | None
    created_at: datetime


class RetrievalLogsResponse(BaseModel):
    logs: list[RetrievalLogRead]
    total: int
    page: int
    page_size: int


class TopDocumentRead(BaseModel):
    doc_id: int
    doc_name: str
    hit_count: int


class RetrievalStatsResponse(BaseModel):
    days: int
    total_queries: int
    zero_hit_count: int
    zero_hit_rate: float
    avg_top1_score: float | None
    avg_embedding_latency_ms: float | None
    avg_retrieval_latency_ms: float | None
    avg_total_latency_ms: float | None
    top_documents: list[TopDocumentRead]


class TokenUsageLogRead(BaseModel):
    id: int
    user_id: int
    conversation_id: int | None
    message_id: int | None
    provider: str
    model_name: str
    call_type: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    estimated_cost: float | None
    metadata: dict[str, Any]
    created_at: datetime


class TokenUsageLogsResponse(BaseModel):
    logs: list[TokenUsageLogRead]
    total: int
    page: int
    page_size: int


class TokenUsagePerUser(BaseModel):
    user_id: int
    email: str
    full_name: str
    input_tokens: int
    output_tokens: int
    total_tokens: int
    call_count: int


class TokenUsageResponse(BaseModel):
    start_date: date | None
    end_date: date | None
    input_tokens: int
    output_tokens: int
    total_tokens: int
    call_count: int
    per_user: list[TokenUsagePerUser]


class AdminConversationRead(BaseModel):
    id: int
    user_id: int
    user_email: str
    user_full_name: str
    title: str
    created_at: datetime
    updated_at: datetime


class AdminConversationsResponse(BaseModel):
    conversations: list[AdminConversationRead]
    total: int
    limit: int
    offset: int


class AdminMessageRead(BaseModel):
    id: int
    role: MessageRole
    content: str
    citations: list[dict[str, Any]]
    input_tokens: int
    output_tokens: int
    created_at: datetime


class AdminConversationDetailResponse(BaseModel):
    conversation: AdminConversationRead
    messages: list[AdminMessageRead]


class SystemPromptRead(BaseModel):
    prompt_text: str
    version: int
    updated_by: int | None
    updated_at: datetime


class SystemPromptUpdate(BaseModel):
    prompt_text: str = Field(min_length=20, max_length=12000)


class SystemPromptUpdateResponse(BaseModel):
    status: str
    version: int
