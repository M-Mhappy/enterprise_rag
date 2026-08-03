from pathlib import Path
from threading import Lock
from typing import Any

from pymilvus import DataType, MilvusClient

from app.core.config import settings
from app.services.chunker import DocumentChunk


CHUNK_OUTPUT_FIELDS = ["id", "doc_id", "doc_name", "section_path", "chunk_index", "chunk_text", "metadata"]

_client: MilvusClient | None = None
_client_lock = Lock()


def _ensure_lite_parent(uri: str) -> None:
    if "://" in uri:
        return
    path = Path(uri)
    if path.suffix:
        path.parent.mkdir(parents=True, exist_ok=True)


def get_milvus_client() -> MilvusClient:
    global _client
    _ensure_lite_parent(settings.milvus_uri)
    if _client is None:
        with _client_lock:
            if _client is None:
                _client = MilvusClient(uri=settings.milvus_uri)
    return _client


def close_milvus_client() -> None:
    global _client
    if _client is None:
        return
    close = getattr(_client, "close", None)
    if callable(close):
        close()
    _client = None


def _vector_index_params(index_type: str) -> dict[str, Any]:
    if index_type == "HNSW":
        return {"M": 16, "efConstruction": 200}
    return {}


def _create_collection(client: MilvusClient, index_type: str) -> None:
    schema = client.create_schema(auto_id=True, enable_dynamic_field=False)
    schema.add_field(field_name="id", datatype=DataType.INT64, is_primary=True, auto_id=True)
    schema.add_field(field_name="doc_id", datatype=DataType.INT64)
    schema.add_field(field_name="doc_name", datatype=DataType.VARCHAR, max_length=512)
    schema.add_field(field_name="section_path", datatype=DataType.VARCHAR, max_length=1024)
    schema.add_field(field_name="chunk_index", datatype=DataType.INT64)
    schema.add_field(field_name="chunk_text", datatype=DataType.VARCHAR, max_length=65535)
    schema.add_field(field_name="embedding", datatype=DataType.FLOAT_VECTOR, dim=settings.embedding_dim)
    schema.add_field(field_name="metadata", datatype=DataType.JSON)

    index_params = client.prepare_index_params()
    index_params.add_index(
        field_name="embedding",
        index_name="idx_embedding",
        index_type=index_type,
        metric_type=settings.milvus_metric_type,
        params=_vector_index_params(index_type),
    )

    client.create_collection(
        collection_name=settings.milvus_collection,
        schema=schema,
        index_params=index_params,
    )


def ensure_collection(client: MilvusClient | None = None) -> str:
    client = client or get_milvus_client()
    if client.has_collection(settings.milvus_collection):
        return f"Milvus collection already exists: {settings.milvus_collection}"

    try:
        _create_collection(client, settings.milvus_index_type)
        index_type = settings.milvus_index_type
    except Exception:
        if settings.milvus_index_type == "FLAT":
            raise
        _create_collection(client, "FLAT")
        index_type = "FLAT"

    return (
        f"Created Milvus collection {settings.milvus_collection} "
        f"with {settings.embedding_dim}d {settings.milvus_metric_type} vectors "
        f"and {index_type} index"
    )


def insert_document_chunks(
    *,
    doc_id: int,
    doc_name: str,
    chunks: list[DocumentChunk],
    embeddings: list[list[float]],
) -> None:
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings length mismatch")
    if not chunks:
        return

    client = get_milvus_client()
    ensure_collection(client)
    rows = [
        {
            "doc_id": doc_id,
            "doc_name": doc_name,
            "section_path": chunk.section_path,
            "chunk_index": chunk.chunk_index,
            "chunk_text": chunk.text,
            "embedding": embedding,
            "metadata": {
                "doc_id": doc_id,
                "doc_name": doc_name,
                "section_path": chunk.section_path,
                "chunk_index": chunk.chunk_index,
                "section_part_index": chunk.section_part_index,
                "section_part_count": chunk.section_part_count,
            },
        }
        for chunk, embedding in zip(chunks, embeddings, strict=True)
    ]
    client.insert(collection_name=settings.milvus_collection, data=rows)


def delete_document_chunks(doc_id: int) -> None:
    client = get_milvus_client()
    if not client.has_collection(settings.milvus_collection):
        return
    client.delete(collection_name=settings.milvus_collection, filter=f"doc_id == {doc_id}")


def search_chunks(query_embedding: list[float], *, limit: int | None = None) -> list[dict[str, Any]]:
    client = get_milvus_client()
    if not client.has_collection(settings.milvus_collection):
        return []
    client.load_collection(settings.milvus_collection)
    results = client.search(
        collection_name=settings.milvus_collection,
        data=[query_embedding],
        limit=limit or settings.top_k,
        output_fields=CHUNK_OUTPUT_FIELDS,
    )
    hits = results[0] if results else []
    normalized: list[dict[str, Any]] = []
    for rank, hit in enumerate(hits, start=1):
        entity = hit.get("entity", hit)
        score = hit.get("distance", hit.get("score", 0.0))
        normalized.append(normalize_chunk(entity, rank=rank, score=float(score), chunk_id=str(hit.get("id", ""))))
    return normalized


def fetch_all_chunks(*, limit: int = 10000) -> list[dict[str, Any]]:
    client = get_milvus_client()
    if not client.has_collection(settings.milvus_collection):
        return []
    client.load_collection(settings.milvus_collection)
    rows = client.query(
        collection_name=settings.milvus_collection,
        filter="doc_id >= 0",
        output_fields=CHUNK_OUTPUT_FIELDS,
        limit=limit,
    )
    chunks = [
        normalize_chunk(row.get("entity", row), rank=0, score=0.0, chunk_id=str(row.get("id", "")))
        for row in rows
    ]
    return sorted(chunks, key=lambda chunk: (int(chunk.get("doc_id") or 0), int(chunk.get("chunk_index") or 0)))


def normalize_chunk(
    entity: dict[str, Any],
    *,
    rank: int,
    score: float,
    chunk_id: str,
    retrieval_source: str = "vector",
) -> dict[str, Any]:
    metadata = entity.get("metadata") or {}
    return {
        "chunk_id": chunk_id or str(entity.get("id", "")),
        "doc_id": entity.get("doc_id"),
        "doc_name": entity.get("doc_name"),
        "section_path": entity.get("section_path") or "",
        "chunk_index": entity.get("chunk_index"),
        "section_part_index": metadata.get("section_part_index"),
        "section_part_count": metadata.get("section_part_count"),
        "chunk_text": entity.get("chunk_text") or "",
        "similarity_score": score,
        "rank": rank,
        "retrieval_source": retrieval_source,
    }
