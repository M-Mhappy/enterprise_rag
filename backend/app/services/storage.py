from datetime import datetime
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings


ALLOWED_EXTENSIONS = {".docx", ".md"}


def validate_upload_filename(filename: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValueError("Only .docx and .md files are supported")
    return suffix


async def save_upload_file(file: UploadFile) -> tuple[Path, str]:
    original_name = file.filename or "upload"
    suffix = validate_upload_filename(original_name)
    now = datetime.now()
    stored_name = f"{uuid4().hex}{suffix}"
    target_dir = settings.upload_dir / f"{now:%Y}" / f"{now:%m}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / stored_name

    size_limit = settings.file_max_size_mb * 1024 * 1024
    written = 0
    with target_path.open("wb") as out_file:
        while chunk := await file.read(1024 * 1024):
            written += len(chunk)
            if written > size_limit:
                out_file.close()
                target_path.unlink(missing_ok=True)
                raise ValueError(f"File exceeds {settings.file_max_size_mb}MB limit")
            out_file.write(chunk)
    await file.seek(0)
    return target_path, stored_name


def delete_file(path: str | Path) -> None:
    Path(path).unlink(missing_ok=True)
