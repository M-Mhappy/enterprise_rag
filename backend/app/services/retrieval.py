from dataclasses import dataclass
from time import perf_counter

from app.core.config import settings
from app.core.milvus_client import fetch_all_chunks, search_chunks
from app.services.bm25 import bm25_search
from app.services.embedding import embed_texts
from app.services.reranker import rerank_documents


@dataclass(frozen=True)
class RetrievalResult:
    chunks: list[dict]
    context_chunks: list[dict]
    hit_count: int
    candidate_count: int
    context_chunk_count: int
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
    dense_chunks = normalize_dense_results(search_chunks(embeddings[0], limit=settings.dense_top_k))
    sparse_chunks = bm25_search(query, fetch_all_chunks(), limit=settings.sparse_top_k)
    candidates = merge_candidates(dense_chunks, sparse_chunks)
    reranked_chunks = await rerank_candidates(query, candidates, top_n=settings.top_k)
    context_chunks = [
        chunk for chunk in reranked_chunks if float(chunk.get("rerank_score") or 0.0) > settings.rerank_score_threshold
    ]
    retrieval_latency_ms = int((perf_counter() - retrieval_start) * 1000)

    scores = [float(chunk.get("rerank_score") or 0.0) for chunk in reranked_chunks]
    top1_score = scores[0] if scores else None
    avg_score = sum(scores) / len(scores) if scores else None
    is_zero_hit = not context_chunks

    return RetrievalResult(
        chunks=reranked_chunks,
        context_chunks=context_chunks,
        hit_count=len(reranked_chunks),
        candidate_count=len(candidates),
        context_chunk_count=len(context_chunks),
        top1_score=top1_score,
        avg_score=avg_score,
        is_zero_hit=is_zero_hit,
        embedding_latency_ms=embedding_latency_ms,
        retrieval_latency_ms=retrieval_latency_ms,
        embedding_provider=provider,
    )


def normalize_dense_results(chunks: list[dict]) -> list[dict]:
    return [
        {
            **chunk,
            "dense_rank": chunk.get("rank"),
            "dense_score": chunk.get("similarity_score"),
        }
        for chunk in chunks
    ]


def merge_candidates(dense_chunks: list[dict], sparse_chunks: list[dict]) -> list[dict]:
    candidates: list[dict] = []
    seen: dict[tuple, dict] = {}

    for chunk in dense_chunks:
        candidate = {**chunk, "retrieval_source": "dense"}
        seen[chunk_key(candidate)] = candidate
        candidates.append(candidate)

    for chunk in sparse_chunks:
        key = chunk_key(chunk)
        if key in seen:
            seen[key]["sparse_rank"] = chunk.get("sparse_rank")
            seen[key]["sparse_score"] = chunk.get("sparse_score")
            seen[key]["retrieval_source"] = "hybrid"
            continue
        candidate = {**chunk, "retrieval_source": "sparse"}
        seen[key] = candidate
        candidates.append(candidate)

    return candidates


async def rerank_candidates(query: str, candidates: list[dict], *, top_n: int) -> list[dict]:
    if not candidates:
        return []
    rerank_items = await rerank_documents(
        query,
        [format_rerank_document(chunk) for chunk in candidates],
        top_n=top_n,
    )
    reranked: list[dict] = []
    for rank, item in enumerate(rerank_items, start=1):
        chunk = {
            **candidates[item.index],
            "rank": rank,
            "rerank_rank": rank,
            "rerank_score": item.score,
            "similarity_score": item.score,
            "injected": item.score > settings.rerank_score_threshold,
        }
        reranked.append(chunk)
    return reranked


def format_rerank_document(chunk: dict) -> str:
    section = chunk.get("section_path") or "全文"
    text = chunk.get("chunk_text") or ""
    return f"章节标题：{section}\n{text}"


def chunk_key(chunk: dict) -> tuple:
    doc_id = chunk.get("doc_id")
    chunk_index = chunk.get("chunk_index")
    if doc_id is not None and chunk_index is not None:
        return ("doc", int(doc_id), int(chunk_index))
    return ("chunk", chunk.get("chunk_id") or id(chunk))
