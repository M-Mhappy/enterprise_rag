from dataclasses import dataclass
import re

from app.core.config import settings
from app.services.document_parser import ParsedBlock


@dataclass(frozen=True)
class DocumentChunk:
    text: str
    section_path: str
    chunk_index: int
    section_part_index: int = 0
    section_part_count: int = 1


SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？；;.!?])\s*")
SUBHEADING_RE = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)


def chunk_blocks(blocks: list[ParsedBlock]) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    chunk_index = 0
    for section_path, content in group_by_section(blocks):
        content_parts = split_section(content, settings.chunk_size)
        part_count = len(content_parts)
        for part_index, content in enumerate(content_parts):
            chunks.append(
                DocumentChunk(
                    text=build_chunk_text(section_path, content),
                    section_path=section_path,
                    chunk_index=chunk_index,
                    section_part_index=part_index,
                    section_part_count=part_count,
                )
            )
            chunk_index += 1
    return chunks


def group_by_section(blocks: list[ParsedBlock]) -> list[tuple[str, str]]:
    grouped: list[tuple[str, list[str]]] = []
    for block in blocks:
        text = normalize_content(block.text)
        if not text:
            continue
        if grouped and grouped[-1][0] == block.section_path:
            grouped[-1][1].append(text)
        else:
            grouped.append((block.section_path, [text]))
    return [(section_path, "\n\n".join(parts).strip()) for section_path, parts in grouped]


def normalize_content(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.splitlines() if line.strip()).strip()


def build_chunk_text(section_path: str, content: str) -> str:
    if section_path == "全文":
        return f"内容：\n{content}"
    return f"章节标题：{section_path}\n内容：\n{content}"


def split_section(content: str, chunk_size: int) -> list[str]:
    normalized = normalize_content(content)
    if not normalized:
        return []
    if len(normalized) <= chunk_size:
        return [normalized]

    subheading_parts = split_by_subheadings(normalized)
    if len(subheading_parts) > 1:
        return split_units(subheading_parts, chunk_size)
    return split_oversized_paragraph(normalized, chunk_size)


def split_by_subheadings(content: str) -> list[str]:
    matches = list(SUBHEADING_RE.finditer(content))
    if not matches:
        return [content]

    parts: list[str] = []
    preface = content[: matches[0].start()].strip()
    if preface:
        parts.append(preface)

    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(content)
        part = content[match.start() : end].strip()
        if part:
            parts.append(part)
    return parts


def split_units(units: list[str], chunk_size: int) -> list[str]:
    parts: list[str] = []
    current: list[str] = []
    current_len = 0

    for unit in units:
        sub_units = split_oversized_paragraph(unit, chunk_size) if len(unit) > chunk_size else [unit]
        for sub_unit in sub_units:
            separator_len = 2 if current else 0
            next_len = current_len + separator_len + len(sub_unit)
            if current and next_len > chunk_size:
                parts.append("\n\n".join(current).strip())
                current = [sub_unit]
                current_len = len(sub_unit)
            else:
                current.append(sub_unit)
                current_len = next_len

    if current:
        parts.append("\n\n".join(current).strip())
    return [part for part in parts if part]


def split_oversized_paragraph(text: str, limit: int) -> list[str]:
    normalized = text.strip()
    if not normalized:
        return []
    if len(normalized) <= limit:
        return [normalized]

    sentences = [item.strip() for item in SENTENCE_SPLIT_RE.split(normalized) if item.strip()]
    if len(sentences) <= 1:
        return hard_split(normalized, limit)

    parts: list[str] = []
    current = ""
    for sentence in sentences:
        if len(sentence) > limit:
            if current:
                parts.append(current)
                current = ""
            parts.extend(hard_split(sentence, limit))
            continue
        if current and len(current) + len(sentence) > limit:
            parts.append(current)
            current = sentence
        else:
            current += sentence
    if current:
        parts.append(current)
    return parts


def hard_split(text: str, limit: int) -> list[str]:
    parts: list[str] = []
    for start in range(0, len(text), limit):
        part = text[start : start + limit].strip()
        if part:
            parts.append(part)
    return parts
