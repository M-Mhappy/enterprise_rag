from decimal import Decimal
from datetime import datetime
from typing import Any
from collections import Counter

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.retrieval_log import RetrievalLog


async def create_retrieval_log(
    session: AsyncSession,
    *,
    conversation_id: int,
    message_id: int | None,
    user_id: int,
    query_text: str,
    retrieved_chunks: list[dict],
    hit_count: int,
    top1_score: float | None,
    avg_score: float | None,
    score_threshold: float,
    is_zero_hit: bool,
    embedding_latency_ms: int | None,
    retrieval_latency_ms: int | None,
) -> RetrievalLog:
    log = RetrievalLog(
        conversation_id=conversation_id,
        message_id=message_id,
        user_id=user_id,
        query_text=query_text,
        retrieved_chunks=retrieved_chunks,
        hit_count=hit_count,
        top1_score=_decimal(top1_score),
        avg_score=_decimal(avg_score),
        score_threshold=_decimal(score_threshold) or Decimal("0.55"),
        is_zero_hit=is_zero_hit,
        embedding_latency_ms=embedding_latency_ms,
        retrieval_latency_ms=retrieval_latency_ms,
    )
    session.add(log)
    await session.flush()
    return log


def _decimal(value: float | None) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(round(value, 6)))


async def list_retrieval_logs(
    session: AsyncSession,
    *,
    limit: int,
    offset: int,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    user_id: int | None = None,
    min_score: float | None = None,
    only_zero_hits: bool = False,
) -> tuple[list[RetrievalLog], int]:
    conditions = _retrieval_conditions(
        start_at=start_at,
        end_at=end_at,
        user_id=user_id,
        min_score=min_score,
        only_zero_hits=only_zero_hits,
    )
    total_result = await session.execute(select(func.count()).select_from(RetrievalLog).where(*conditions))
    total = int(total_result.scalar_one())

    result = await session.execute(
        select(RetrievalLog).where(*conditions).order_by(RetrievalLog.created_at.desc()).limit(limit).offset(offset)
    )
    return list(result.scalars().all()), total


async def get_retrieval_stats(
    session: AsyncSession,
    *,
    start_at: datetime,
    end_at: datetime | None = None,
    top_document_limit: int = 10,
) -> dict[str, Any]:
    conditions = _retrieval_conditions(start_at=start_at, end_at=end_at)
    result = await session.execute(
        select(
            func.count(RetrievalLog.id),
            func.coalesce(func.sum(cast(RetrievalLog.is_zero_hit, Integer)), 0),
            func.avg(RetrievalLog.top1_score),
            func.avg(RetrievalLog.embedding_latency_ms),
            func.avg(RetrievalLog.retrieval_latency_ms),
        ).where(*conditions)
    )
    total, zero_hits, avg_top1, avg_embedding_latency, avg_retrieval_latency = result.one()
    top_documents = await list_top_documents(
        session,
        limit=top_document_limit,
        start_at=start_at,
        end_at=end_at,
    )
    avg_total_latency = None
    if avg_embedding_latency is not None and avg_retrieval_latency is not None:
        avg_total_latency = float(avg_embedding_latency) + float(avg_retrieval_latency)
    return {
        "total_queries": int(total or 0),
        "zero_hit_count": int(zero_hits or 0),
        "avg_top1_score": _float_or_none(avg_top1),
        "avg_embedding_latency_ms": _float_or_none(avg_embedding_latency),
        "avg_retrieval_latency_ms": _float_or_none(avg_retrieval_latency),
        "avg_total_latency_ms": round(avg_total_latency, 2) if avg_total_latency is not None else None,
        "top_documents": top_documents,
    }


async def list_top_documents(
    session: AsyncSession,
    *,
    limit: int,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    include_zero_hits: bool = False,
) -> list[dict[str, Any]]:
    conditions = _retrieval_conditions(start_at=start_at, end_at=end_at)
    if not include_zero_hits:
        conditions.append(RetrievalLog.is_zero_hit.is_(False))
    result = await session.execute(select(RetrievalLog.retrieved_chunks).where(*conditions))
    counter: Counter[tuple[int, str]] = Counter()
    for chunks in result.scalars().all():
        for chunk in chunks or []:
            if chunk.get("injected") is False:
                continue
            doc_id = chunk.get("doc_id")
            doc_name = chunk.get("doc_name") or ""
            if doc_id is None:
                continue
            counter[(int(doc_id), doc_name)] += 1
    return [
        {"doc_id": doc_id, "doc_name": doc_name, "hit_count": hit_count}
        for (doc_id, doc_name), hit_count in counter.most_common(limit)
    ]


def _retrieval_conditions(
    *,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    user_id: int | None = None,
    min_score: float | None = None,
    only_zero_hits: bool = False,
) -> list:
    conditions = []
    if start_at is not None:
        conditions.append(RetrievalLog.created_at >= start_at)
    if end_at is not None:
        conditions.append(RetrievalLog.created_at < end_at)
    if user_id is not None:
        conditions.append(RetrievalLog.user_id == user_id)
    if min_score is not None:
        conditions.append(RetrievalLog.top1_score >= _decimal(min_score))
    if only_zero_hits:
        conditions.append(RetrievalLog.is_zero_hit.is_(True))
    return conditions


def _float_or_none(value) -> float | None:
    if value is None:
        return None
    return round(float(value), 4)
