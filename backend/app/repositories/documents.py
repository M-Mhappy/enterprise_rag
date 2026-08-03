from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document


async def create_document(
    session: AsyncSession,
    *,
    filename: str,
    original_filename: str,
    file_path: str,
    content_hash: str,
    mime_type: str | None,
    uploaded_by: int,
    chunk_count: int = 0,
    status: str = "active",
) -> Document:
    document = Document(
        filename=filename,
        original_filename=original_filename,
        file_path=file_path,
        content_hash=content_hash,
        mime_type=mime_type,
        uploaded_by=uploaded_by,
        chunk_count=chunk_count,
        status=status,
    )
    session.add(document)
    await session.flush()
    return document


async def get_document_by_id(session: AsyncSession, doc_id: int) -> Document | None:
    result = await session.execute(select(Document).where(Document.id == doc_id))
    return result.scalar_one_or_none()


async def list_documents(session: AsyncSession, *, include_deleted: bool = False) -> list[Document]:
    stmt = select(Document).order_by(Document.created_at.desc())
    if not include_deleted:
        stmt = stmt.where(Document.status != "deleted")
    result = await session.execute(stmt)
    return list(result.scalars().all())
