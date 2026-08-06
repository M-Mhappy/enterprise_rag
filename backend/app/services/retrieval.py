from dataclasses import dataclass
from time import perf_counter
from typing import Any

from app.core.config import settings
from app.core.milvus_client import search_chunks, search_structure_chunks
from app.services.embedding import embed_texts
from app.services.knowledge_catalog import get_knowledge_catalog_text
from app.services.query_planner import QueryPlan, plan_query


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
    needs_retrieval: bool
    direct_answer: str
    standalone_question: str
    query_variants: list[str]
    route_reason: str
    planner_input_tokens: int
    planner_output_tokens: int
    planner_model_name: str


async def retrieve_relevant_chunks(query: str, history_text: str = "无") -> RetrievalResult:
    retrieval_start = perf_counter()
    catalog_text = await get_knowledge_catalog_text()
    plan = await plan_query(query, catalog_text, history_text)

    if not plan.needs_retrieval:
        return empty_result(
            plan=plan,
            direct_answer=plan.answer,
            retrieval_latency_ms=int((perf_counter() - retrieval_start) * 1000),
        )

    embedding_start = perf_counter()
    embeddings, provider = await embed_texts(plan.query_variants)
    embedding_latency_ms = int((perf_counter() - embedding_start) * 1000)

    structure_chunks = structure_dense_search_variants(plan.query_variants, embeddings, limit=settings.structure_top_k)
    dense_chunks = dense_search_variants(plan.query_variants, embeddings, limit=settings.dense_top_k)
    candidates = merge_candidates(structure_chunks, dense_chunks)
    ranked_chunks = score_candidates(candidates, top_n=settings.top_k)
    context_chunks = [
        chunk
        for chunk in ranked_chunks
        if float(chunk.get("final_score") or 0.0) > settings.final_score_threshold
    ]
    retrieval_latency_ms = int((perf_counter() - retrieval_start) * 1000)

    scores = [float(chunk.get("final_score") or 0.0) for chunk in ranked_chunks]
    top1_score = scores[0] if scores else None
    avg_score = sum(scores) / len(scores) if scores else None

    return RetrievalResult(
        chunks=ranked_chunks,
        context_chunks=context_chunks,
        hit_count=len(ranked_chunks),
        candidate_count=len(candidates),
        context_chunk_count=len(context_chunks),
        top1_score=top1_score,
        avg_score=avg_score,
        is_zero_hit=not context_chunks,
        embedding_latency_ms=embedding_latency_ms,
        retrieval_latency_ms=retrieval_latency_ms,
        embedding_provider=provider,
        needs_retrieval=True,
        direct_answer="",
        standalone_question=plan.standalone_question,
        query_variants=plan.query_variants,
        route_reason=plan.reason,
        planner_input_tokens=plan.llm_result.input_tokens,
        planner_output_tokens=plan.llm_result.output_tokens,
        planner_model_name=plan.llm_result.model_name,
    )


def empty_result(
    *,
    plan: QueryPlan,
    direct_answer: str,
    retrieval_latency_ms: int,
) -> RetrievalResult:
    return RetrievalResult(
        chunks=[],
        context_chunks=[],
        hit_count=0,
        candidate_count=0,
        context_chunk_count=0,
        top1_score=None,
        avg_score=None,
        is_zero_hit=False,
        embedding_latency_ms=0,
        retrieval_latency_ms=retrieval_latency_ms,
        embedding_provider="none",
        needs_retrieval=False,
        direct_answer=direct_answer,
        standalone_question=plan.standalone_question,
        query_variants=plan.query_variants,
        route_reason=plan.reason,
        planner_input_tokens=plan.llm_result.input_tokens,
        planner_output_tokens=plan.llm_result.output_tokens,
        planner_model_name=plan.llm_result.model_name,
    )


def structure_dense_search_variants(
    variants: list[str],
    embeddings: list[list[float]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    best_by_chunk: dict[tuple, dict[str, Any]] = {}
    for variant_index, (variant, embedding) in enumerate(zip(variants, embeddings, strict=True), start=1):
        for chunk in search_structure_chunks(embedding, limit=limit):
            score = float(chunk.get("similarity_score") or 0.0)
            if score <= settings.structure_score_threshold:
                continue
            key = chunk_key(chunk)
            current = best_by_chunk.get(key)
            if current is not None and float(current.get("structure_score") or 0.0) >= score:
                continue
            best_by_chunk[key] = {
                **chunk,
                "structure_rank": chunk.get("rank"),
                "structure_score": score,
                "structure_query_variant": variant,
                "structure_variant_index": variant_index,
                "retrieval_source": "structure",
            }
    return sorted(best_by_chunk.values(), key=lambda chunk: float(chunk.get("structure_score") or 0.0), reverse=True)


def dense_search_variants(
    variants: list[str],
    embeddings: list[list[float]],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    best_by_chunk: dict[tuple, dict[str, Any]] = {}
    for variant_index, (variant, embedding) in enumerate(zip(variants, embeddings, strict=True), start=1):
        for chunk in search_chunks(embedding, limit=limit):
            key = chunk_key(chunk)
            score = float(chunk.get("similarity_score") or 0.0)
            current = best_by_chunk.get(key)
            if current is not None and float(current.get("dense_score") or 0.0) >= score:
                continue
            best_by_chunk[key] = {
                **chunk,
                "dense_rank": chunk.get("rank"),
                "dense_score": score,
                "dense_query_variant": variant,
                "dense_variant_index": variant_index,
                "retrieval_source": "dense",
            }
    return sorted(best_by_chunk.values(), key=lambda chunk: float(chunk.get("dense_score") or 0.0), reverse=True)


def merge_candidates(structure_chunks: list[dict], dense_chunks: list[dict]) -> list[dict]:
    candidates: dict[tuple, dict] = {}

    for chunk in structure_chunks:
        candidates[chunk_key(chunk)] = {**chunk}

    for chunk in dense_chunks:
        key = chunk_key(chunk)
        if key not in candidates:
            candidates[key] = {**chunk}
            continue
        candidates[key].update(
            {
                "dense_rank": chunk.get("dense_rank"),
                "dense_score": chunk.get("dense_score"),
                "dense_query_variant": chunk.get("dense_query_variant"),
                "dense_variant_index": chunk.get("dense_variant_index"),
                "similarity_score": chunk.get("similarity_score"),
                "retrieval_source": "hybrid",
            }
        )
    return list(candidates.values())


def score_candidates(candidates: list[dict], *, top_n: int) -> list[dict]:
    if not candidates:
        return []

    scored: list[dict] = []
    for chunk in candidates:
        structure_score = float(chunk.get("structure_score") or 0.0)
        dense_score = float(chunk.get("dense_score") or 0.0)
        final_score = (
            structure_score * settings.structure_score_weight
            + dense_score * settings.dense_score_weight
        )
        scored.append(
            {
                **chunk,
                "final_score": round(final_score, 6),
                "similarity_score": round(final_score, 6),
            }
        )

    ranked = sorted(scored, key=lambda chunk: float(chunk.get("final_score") or 0.0), reverse=True)[:top_n]
    for rank, chunk in enumerate(ranked, start=1):
        chunk["rank"] = rank
        chunk["final_rank"] = rank
        chunk["injected"] = float(chunk.get("final_score") or 0.0) > settings.final_score_threshold
    return ranked


def extract_chunk_content(chunk_text: str) -> str:
    lines = chunk_text.splitlines()
    if lines and (lines[0].startswith("章节标题：") or lines[0].startswith("标题路径：")):
        lines = lines[1:]
    if lines and lines[0].strip() == "内容：":
        lines = lines[1:]
    return "\n".join(lines).strip()


def chunk_key(chunk: dict) -> tuple:
    doc_id = chunk.get("doc_id")
    chunk_index = chunk.get("chunk_index")
    if doc_id is not None and chunk_index is not None:
        return ("doc", int(doc_id), int(chunk_index))
    return ("chunk", chunk.get("chunk_id") or id(chunk))
