from dataclasses import dataclass
from pathlib import Path
import re

from docx import Document as DocxDocument


HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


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
    section_stack: list[str] = []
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
            flush()
            level = len(heading.group(1))
            title = heading.group(2).strip()
            section_stack = section_stack[: level - 1]
            section_stack.append(title)
            current_section = " > ".join(section_stack)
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
    section_stack: list[str] = []
    current_section = "全文"

    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        style_name = paragraph.style.name if paragraph.style is not None else ""
        if style_name.startswith("Heading"):
            level = _heading_level(style_name)
            section_stack = section_stack[: level - 1]
            section_stack.append(text)
            current_section = " > ".join(section_stack)
            continue
        blocks.append(ParsedBlock(text=text, section_path=current_section))
    return blocks


def _heading_level(style_name: str) -> int:
    match = re.search(r"(\d+)", style_name)
    if match is None:
        return 1
    return max(1, min(6, int(match.group(1))))
