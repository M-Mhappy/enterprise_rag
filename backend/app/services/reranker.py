from dataclasses import dataclass

import httpx

from app.core.config import settings


class RerankerError(RuntimeError):
    pass


@dataclass(frozen=True)
class RerankItem:
    index: int
    score: float


async def rerank_documents(query: str, documents: list[str], *, top_n: int) -> list[RerankItem]:
    if not documents or top_n <= 0:
        return []
    if not settings.siliconflow_api_key:
        raise RerankerError("SILICONFLOW_API_KEY is required")

    headers = {
        "Authorization": f"Bearer {settings.siliconflow_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(60.0)
    async with httpx.AsyncClient(base_url=settings.embedding_base_url, timeout=timeout) as client:
        try:
            response = await client.post(
                "/rerank",
                headers=headers,
                json={
                    "model": settings.reranker_model,
                    "query": query,
                    "documents": documents,
                    "top_n": min(top_n, len(documents)),
                    "return_documents": False,
                },
            )
        except httpx.RequestError as exc:
            raise RerankerError(f"Reranker API request failed: {exc.__class__.__name__}") from exc
    if response.status_code >= 400:
        raise RerankerError(f"Reranker API failed: {response.status_code} {response.text}")

    payload = response.json()
    results = payload.get("results") or []
    return [
        RerankItem(
            index=int(item["index"]),
            score=float(item.get("relevance_score") or item.get("score") or 0.0),
        )
        for item in results
        if "index" in item
    ]
