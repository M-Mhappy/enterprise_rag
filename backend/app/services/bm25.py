from collections import Counter
from math import log
import re
from typing import Any


TOKEN_RE = re.compile(r"[a-zA-Z0-9_.+-]+|[\u4e00-\u9fff]")


def bm25_search(query: str, chunks: list[dict[str, Any]], *, limit: int) -> list[dict[str, Any]]:
    if not query.strip() or not chunks or limit <= 0:
        return []

    documents = [tokenize(chunk.get("chunk_text") or "") for chunk in chunks]
    query_terms = tokenize(query)
    if not query_terms:
        return []

    doc_count = len(documents)
    avg_doc_len = sum(len(document) for document in documents) / doc_count
    if avg_doc_len == 0:
        return []
    document_frequency = Counter(term for document in documents for term in set(document))

    scored: list[tuple[float, dict[str, Any]]] = []
    for chunk, document in zip(chunks, documents, strict=True):
        score = bm25_score(
            query_terms=query_terms,
            document=document,
            document_frequency=document_frequency,
            doc_count=doc_count,
            avg_doc_len=avg_doc_len,
        )
        if score > 0:
            scored.append((score, chunk))

    ranked = sorted(scored, key=lambda item: item[0], reverse=True)[:limit]
    return [
        {
            **chunk,
            "sparse_rank": index,
            "sparse_score": round(score, 6),
        }
        for index, (score, chunk) in enumerate(ranked, start=1)
    ]


def bm25_score(
    *,
    query_terms: list[str],
    document: list[str],
    document_frequency: Counter[str],
    doc_count: int,
    avg_doc_len: float,
) -> float:
    if not document:
        return 0.0

    k1 = 1.5
    b = 0.75
    term_frequency = Counter(document)
    score = 0.0
    doc_len = len(document)

    for term in query_terms:
        frequency = term_frequency.get(term, 0)
        if frequency == 0:
            continue
        df = document_frequency.get(term, 0)
        idf = log(1 + (doc_count - df + 0.5) / (df + 0.5))
        denominator = frequency + k1 * (1 - b + b * doc_len / avg_doc_len)
        score += idf * frequency * (k1 + 1) / denominator
    return score


def tokenize(text: str) -> list[str]:
    raw_tokens = [match.group(0).lower() for match in TOKEN_RE.finditer(text)]
    tokens: list[str] = []
    chinese_buffer: list[str] = []

    def flush_chinese() -> None:
        if not chinese_buffer:
            return
        if len(chinese_buffer) == 1:
            tokens.append(chinese_buffer[0])
        else:
            tokens.extend(chinese_buffer)
            tokens.extend("".join(chinese_buffer[index : index + 2]) for index in range(len(chinese_buffer) - 1))
        chinese_buffer.clear()

    for token in raw_tokens:
        if is_chinese_char(token):
            chinese_buffer.append(token)
            continue
        flush_chinese()
        tokens.append(token)

    flush_chinese()
    return tokens


def is_chinese_char(token: str) -> bool:
    return len(token) == 1 and "\u4e00" <= token <= "\u9fff"
