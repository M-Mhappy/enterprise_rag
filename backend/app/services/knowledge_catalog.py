import json
from collections import defaultdict
from typing import Any

from app.core.config import settings
from app.core.milvus_client import fetch_all_chunks
from app.core.redis_client import redis_client


CATALOG_CACHE_KEY = "knowledge_catalog:v1"


async def get_knowledge_catalog_text() -> str:
    cached = await redis_client.get(CATALOG_CACHE_KEY)
    if cached:
        return cached

    catalog = build_catalog(fetch_all_chunks())
    text = format_catalog(catalog)
    await redis_client.set(CATALOG_CACHE_KEY, text, ex=settings.redis_prompt_ttl)
    return text


async def invalidate_knowledge_catalog_cache() -> None:
    await redis_client.delete(CATALOG_CACHE_KEY)


def build_catalog(chunks: list[dict[str, Any]]) -> dict[str, list[str]]:
    sections_by_doc: dict[str, list[str]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    for chunk in chunks:
        doc_name = str(chunk.get("doc_name") or "").strip()
        section = str(chunk.get("section_path") or "全文").strip()
        if not doc_name:
            continue
        key = (doc_name, section)
        if key in seen:
            continue
        seen.add(key)
        sections_by_doc[doc_name].append(section)
    return dict(sections_by_doc)


def format_catalog(catalog: dict[str, list[str]]) -> str:
    if not catalog:
        return "当前知识库暂无文档。"
    blocks: list[str] = []
    for doc_name in sorted(catalog):
        sections = catalog[doc_name]
        section_lines = [f"- {section}" for section in sections[:80]]
        blocks.append("\n".join([doc_name, *section_lines]))
    return "\n\n".join(blocks)


def catalog_to_json(catalog: dict[str, list[str]]) -> str:
    return json.dumps(catalog, ensure_ascii=False)
