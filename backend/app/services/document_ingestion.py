import hashlib
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.milvus_client import build_structure_text, delete_document_chunks, insert_document_chunks
from app.models.document import Document
from app.repositories.documents import create_document, get_document_by_id
from app.services.chunker import chunk_blocks
from app.services.document_parser import parse_document
from app.services.embedding import embed_texts
from app.services.knowledge_catalog import invalidate_knowledge_catalog_cache
from app.services.storage import delete_file, save_upload_file


class DocumentIngestionError(RuntimeError):
    pass


async def ingest_document(
    session: AsyncSession,
    *,
    file: UploadFile,
    uploaded_by: int,
) -> tuple[Document, str]:
    saved_path: Path | None = None
    document: Document | None = None
    try:
        saved_path, stored_name = await save_upload_file(file)
        content_hash = sha256_file(saved_path)
        blocks = parse_document(saved_path)
        chunks = chunk_blocks(blocks)
        if not chunks:
            raise DocumentIngestionError("No text content could be extracted from the document")

        original_filename = file.filename or stored_name
        document = await create_document(
            session,
            filename=stored_name,
            original_filename=original_filename,
            file_path=str(saved_path),
            content_hash=content_hash,
            mime_type=file.content_type,
            uploaded_by=uploaded_by,
            status="active",
        )
        await session.flush()

        chunk_texts = [chunk.text for chunk in chunks]
        structure_texts = [build_structure_text(original_filename, chunk) for chunk in chunks]
        embeddings, provider = await embed_texts([*chunk_texts, *structure_texts])
        chunk_embeddings = embeddings[: len(chunks)]
        structure_embeddings = embeddings[len(chunks) :]
        insert_document_chunks(
            doc_id=document.id,
            doc_name=original_filename,
            chunks=chunks,
            embeddings=chunk_embeddings,
            structure_embeddings=structure_embeddings,
        )

        document.chunk_count = len(chunks)
        await session.commit()
        await invalidate_knowledge_catalog_cache()
        await session.refresh(document)
        return document, provider
    except Exception:
        await session.rollback()
        if document is not None:
            delete_document_chunks(document.id)
        if saved_path is not None:
            delete_file(saved_path)
        raise


async def delete_document(session: AsyncSession, *, doc_id: int) -> Document | None:
    document = await get_document_by_id(session, doc_id)
    if document is None or document.status == "deleted":
        return None

    delete_document_chunks(doc_id)
    delete_file(document.file_path)
    document.status = "deleted"
    await session.commit()
    await invalidate_knowledge_catalog_cache()
    await session.refresh(document)
    return document


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
