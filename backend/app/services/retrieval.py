from dataclasses import dataclass
from time import perf_counter

from app.core.config import settings
from app.core.milvus_client import search_chunks
from app.services.embedding import embed_texts


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[dict]
    hit_count: int
    top1_score: float | None
    avg_score: float | None
    is_zero_hit: bool
    embedding_latency_ms: int
    retrieval_latency_ms: int
    embedding_provider: str


async def retrieve_relevant_chunks(query: str) -> RetrievalResult:
    embedding_start = perf_counter()
    embeddings, provider = await embed_texts([query])
    embedding_latency_ms = int((perf_counter() - embedding_start) * 1000)

    retrieval_start = perf_counter()
    chunks = search_chunks(embeddings[0], limit=settings.top_k)
    retrieval_latency_ms = int((perf_counter() - retrieval_start) * 1000)

    scores = [float(chunk["similarity_score"]) for chunk in chunks]
    top1_score = scores[0] if scores else None
    avg_score = sum(scores) / len(scores) if scores else None
    is_zero_hit = not chunks or top1_score is None or top1_score < settings.retrieval_score_threshold

    return RetrievalResult(
        chunks=chunks,
        hit_count=len(chunks),
        top1_score=top1_score,
        avg_score=avg_score,
        is_zero_hit=is_zero_hit,
        embedding_latency_ms=embedding_latency_ms,
        retrieval_latency_ms=retrieval_latency_ms,
        embedding_provider=provider,
    )
