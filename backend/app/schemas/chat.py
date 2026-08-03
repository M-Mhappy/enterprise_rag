from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.message import MessageRole


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    conversation_id: int | None = None


class ChatResponse(BaseModel):
    answer: str
    citations: list[dict[str, Any]]
    conversation_id: int
    tokens_used: dict[str, int]
    retrieval: dict[str, Any]


class ConversationRead(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime


class MessageRead(BaseModel):
    id: int
    role: MessageRole
    content: str
    citations: list[dict[str, Any]]
    input_tokens: int
    output_tokens: int
    created_at: datetime
