from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from app.core.config import settings


def _allowed_extensions() -> set[str]:
    """允许的附件扩展名（来自配置，小写）。"""
    return {
        ext.strip().lower()
        for ext in settings.expense_attachment_allowed_ext.split(",")
        if ext.strip()
    }


async def save_attachment(file: UploadFile) -> tuple[Path, str, str, int]:
    """保存报销附件到磁盘，返回 (目标路径, 存储名, mime, 字节数)。

    - 仅允许配置的扩展名（默认 .jpg/.jpeg/.png/.pdf）
    - 单文件大小不超过 expense_attachment_max_size_mb
    - 超限或类型非法时抛 ValueError，并清理已写文件
    """
    original = file.filename or "attachment"
    suffix = Path(original).suffix.lower()
    if suffix not in _allowed_extensions():
        raise ValueError(f"不支持的附件类型: {suffix or '(无扩展名)'}")

    stored_name = f"{uuid4().hex}{suffix}"
    target_dir = settings.expense_upload_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / stored_name

    size_limit = settings.expense_attachment_max_size_mb * 1024 * 1024
    written = 0
    oversize = False
    with target.open("wb") as out_file:
        while chunk := await file.read(1024 * 1024):
            written += len(chunk)
            if written > size_limit:
                oversize = True
                break
            out_file.write(chunk)
    if oversize:
        # 先退出 with 关闭文件再删除，避免 Windows 下删除被占用文件失败
        target.unlink(missing_ok=True)
        raise ValueError(f"附件超过 {settings.expense_attachment_max_size_mb}MB 限制")
    await file.seek(0)
    return target, stored_name, file.content_type or "application/octet-stream", written
