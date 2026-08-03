from dataclasses import dataclass
from pathlib import Path
import re

from docx import Document as DocxDocument


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
SECTION_HEADING_LEVEL = 2
CONTENT_HEADING_LEVEL = 3


@dataclass(frozen=True)
class ParsedBlock:
    text: str
    section_path: str


def parse_document(path: Path) -> list[ParsedBlock]:
    suffix = path.suffix.lower()
    if suffix == ".md":
        return parse_markdown(path)
    if suffix == ".docx":
        return parse_docx(path)
    raise ValueError(f"Unsupported file type: {suffix}")


def parse_markdown(path: Path) -> list[ParsedBlock]:
    blocks: list[ParsedBlock] = []
    buffer: list[str] = []
    current_section = "全文"

    def flush() -> None:
        nonlocal buffer
        text = "\n".join(line for line in buffer if line.strip()).strip()
        if text:
            blocks.append(ParsedBlock(text=text, section_path=current_section))
        buffer = []

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip()
        heading = HEADING_RE.match(line)
        if heading:
            level = len(heading.group(1))
            title = heading.group(2).strip()
            if level == SECTION_HEADING_LEVEL:
                flush()
                current_section = title
                continue
            if level == CONTENT_HEADING_LEVEL:
                buffer.append(f"### {title}")
                continue
            if level > CONTENT_HEADING_LEVEL:
                buffer.append(f"{'#' * level} {title}")
                continue
            continue
        if line.strip() == "---":
            flush()
            continue
        buffer.append(line)
    flush()
    return blocks


def parse_docx(path: Path) -> list[ParsedBlock]:
    document = DocxDocument(path)
    blocks: list[ParsedBlock] = []
    buffer: list[str] = []
    current_section = "全文"

    def flush() -> None:
        nonlocal buffer
        text = "\n".join(buffer).strip()
        if text:
            blocks.append(ParsedBlock(text=text, section_path=current_section))
        buffer = []

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name if paragraph.style is not None else ""
        level = heading_level(style_name)
        if level == SECTION_HEADING_LEVEL:
            flush()
            current_section = text
            continue
        if level == CONTENT_HEADING_LEVEL:
            buffer.append(f"### {text}")
            continue
        if level is not None:
            continue
        buffer.append(text)
    flush()
    return blocks


def heading_level(style_name: str) -> int | None:
    if not (style_name.startswith("Heading") or style_name.startswith("标题")):
        return None
    match = re.search(r"(\d+)", style_name)
    if match is None:
        return 1
    level = max(1, min(6, int(match.group(1))))
    return level
