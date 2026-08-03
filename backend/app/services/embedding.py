from typing import Literal

import httpx

from app.core.config import settings


EmbeddingProvider = Literal["siliconflow"]


class EmbeddingError(RuntimeError):
    pass


async def embed_texts(texts: list[str]) -> tuple[list[list[float]], EmbeddingProvider]:
    if not texts:
        return [], "siliconflow"
    if not settings.siliconflow_api_key:
        raise EmbeddingError("SILICONFLOW_API_KEY is required")
    return await embed_with_siliconflow(texts), "siliconflow"


async def embed_with_siliconflow(texts: list[str]) -> list[list[float]]:
    vectors: list[list[float]] = []
    headers = {
        "Authorization": f"Bearer {settings.siliconflow_api_key}",
        "Content-Type": "application/json",
    }
    timeout = httpx.Timeout(60.0)
    async with httpx.AsyncClient(base_url=settings.embedding_base_url, timeout=timeout) as client:
        for start in range(0, len(texts), settings.embedding_batch_size):
            batch = texts[start : start + settings.embedding_batch_size]
            try:
                response = await client.post(
                    "/embeddings",
                    headers=headers,
                    json={"model": settings.embedding_model, "input": batch},
                )
            except httpx.RequestError as exc:
                raise EmbeddingError(f"Embedding API request failed: {exc.__class__.__name__}") from exc
            if response.status_code >= 400:
                raise EmbeddingError(f"Embedding API failed: {response.status_code} {response.text}")
            payload = response.json()
            data = sorted(payload.get("data", []), key=lambda item: item.get("index", 0))
            vectors.extend(item["embedding"] for item in data)
    if len(vectors) != len(texts):
        raise EmbeddingError("Embedding API returned an unexpected number of vectors")
    return vectors
