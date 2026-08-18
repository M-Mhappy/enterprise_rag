import io
import shutil
import tempfile
from pathlib import Path

import pytest
from fastapi import UploadFile

from app.core.config import settings
from app.services.expense_attachments import save_attachment


def _upload(filename: str, data: bytes = b"fake-content", content_type: str = "image/png"):
    return UploadFile(
        filename=filename,
        file=io.BytesIO(data),
        headers={"content-type": content_type},
    )


@pytest.fixture
def upload_dir():
    """独立临时目录（Windows 下 tmp_path 权限受限，用 mkdtemp）。"""
    d = tempfile.mkdtemp(prefix="exp_attach_test_")
    yield d
    shutil.rmtree(d, ignore_errors=True)


async def test_save_png_ok(upload_dir, monkeypatch):
    """合法图片保存成功，返回存储名/大小。"""
    monkeypatch.setattr(settings, "expense_upload_dir", Path(upload_dir))
    path, stored, mime, size = await save_attachment(_upload("invoice.png", b"\x89PNG" + b"0" * 100))
    assert path.exists()
    assert stored.endswith(".png")
    assert mime == "image/png"
    assert size == 104


async def test_save_pdf_ok(upload_dir, monkeypatch):
    """合法 PDF 保存成功。"""
    monkeypatch.setattr(settings, "expense_upload_dir", Path(upload_dir))
    path, stored, mime, size = await save_attachment(
        _upload("invoice.pdf", b"%PDF-1.4", content_type="application/pdf")
    )
    assert path.exists()
    assert stored.endswith(".pdf")
    assert mime == "application/pdf"


async def test_reject_bad_extension(upload_dir, monkeypatch):
    """非法扩展名被拒绝且不落盘。"""
    monkeypatch.setattr(settings, "expense_upload_dir", Path(upload_dir))
    with pytest.raises(ValueError):
        await save_attachment(_upload("invoice.exe", b"x", content_type="application/octet-stream"))
    assert __import__("os").listdir(upload_dir) == []


async def test_reject_oversize(upload_dir, monkeypatch):
    """超过大小限制被拒绝且清理已写文件。"""
    monkeypatch.setattr(settings, "expense_upload_dir", Path(upload_dir))
    monkeypatch.setattr(settings, "expense_attachment_max_size_mb", 1)
    big = b"a" * (1024 * 1024 + 10)
    with pytest.raises(ValueError):
        await save_attachment(_upload("big.png", big))
    assert __import__("os").listdir(upload_dir) == []
