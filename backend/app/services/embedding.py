import hashlib
import math
from typing import Literal

import httpx

from app.core.config import settings


EmbeddingProvider = Literal["siliconflow", "local-dev"]


class EmbeddingError(RuntimeError):
    pass


async def embed_texts(texts: list[str]) -> tuple[list[list[float]], EmbeddingProvider]:
    if not texts:
        return [], "local-dev"
    if settings.siliconflow_api_key:
        return await embed_with_siliconflow(texts), "siliconflow"
    if settings.environment == "development":
        return [local_hash_embedding(text, settings.embedding_dim) for text in texts], "local-dev"
    raise EmbeddingError("SILICONFLOW_API_KEY is required outside development")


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


def local_hash_embedding(text: str, dim: int) -> list[float]:
    values = [0.0] * dim
    for token in local_tokens(text):
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        values[index] += sign
    if not any(values):
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        for i in range(dim):
            values[i] = ((digest[i % len(digest)] / 255.0) * 2.0) - 1.0
    norm = math.sqrt(sum(value * value for value in values))
    if norm == 0:
        return values
    return [value / norm for value in values]


def local_tokens(text: str) -> list[str]:
    compact = "".join(text.split())
    tokens = text.split()
    if len(compact) >= 2:
        tokens.extend(compact[i : i + 2] for i in range(len(compact) - 1))
    if len(compact) >= 3:
        tokens.extend(compact[i : i + 3] for i in range(len(compact) - 2))
    return tokens or [text]
