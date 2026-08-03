from dataclasses import dataclass

from app.core.config import settings
from app.services.document_parser import ParsedBlock


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    section_path: str
    chunk_index: int


def chunk_blocks(blocks: list[ParsedBlock]) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    chunk_index = 0
    for block in blocks:
        for text in split_text(block.text, settings.chunk_size, settings.chunk_overlap):
            chunks.append(
                DocumentChunk(
                    text=text,
                    section_path=block.section_path,
                    chunk_index=chunk_index,
                )
            )
            chunk_index += 1
    return chunks


def split_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    normalized = "\n".join(line.strip() for line in text.splitlines() if line.strip()).strip()
    if not normalized:
        return []
    if len(normalized) <= chunk_size:
        return [normalized]

    chunks: list[str] = []
    start = 0
    while start < len(normalized):
        end = min(len(normalized), start + chunk_size)
        if end < len(normalized):
            boundary = max(
                normalized.rfind("\n", start, end),
                normalized.rfind("。", start, end),
                normalized.rfind("；", start, end),
                normalized.rfind(".", start, end),
            )
            if boundary > start + chunk_size // 2:
                end = boundary + 1
        chunk = normalized[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(normalized):
            break
        start = max(0, end - overlap)
    return chunks
