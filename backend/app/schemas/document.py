from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    original_filename: str
    chunk_count: int
    status: str
    uploaded_by: int | None
    created_at: datetime
    updated_at: datetime


class DocumentUploadResponse(BaseModel):
    doc_id: int
    filename: str
    chunk_count: int
    embedding_provider: str
