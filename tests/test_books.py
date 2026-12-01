"""Tests for e-book extraction."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

from sksbufe.books import extract_books

_FB2 = (
    b"<?xml version='1.0' encoding='utf-8'?>"
    b"<FictionBook><description><title-info>"
    b"<author><first-name>Jane</first-name><last-name>Doe</last-name></author>"
    b"<book-title>My Book</book-title></title-info></description>"
    b"<body><p>text</p></body></FictionBook>"
)


def _build_epub() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr(
            "content.opf",
            "<package><metadata xmlns:dc='x'>"
            "<dc:title>Hitchhiker</dc:title><dc:creator>Adams</dc:creator>"
            "</metadata></package>",
        )
    return buf.getvalue()


def _build_fb2_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("book.fb2", _FB2)
    return buf.getvalue()


def test_extract_books(tmp_path: Path) -> None:
    gap = b"\x00" * 50
    blob = gap + _build_epub() + gap + _build_fb2_zip() + gap + _FB2 + gap
    sbu = tmp_path / "b.sbu"
    sbu.write_bytes(blob)
    out = tmp_path / "books"
    counts = extract_books(sbu, out)
    assert counts["epub"] == 1
    assert counts["fb2"] >= 1
    epubs = list(out.glob("*.epub"))
    assert any("Adams" in p.name for p in epubs)
    assert any("Jane Doe" in p.name for p in out.glob("*.fb2"))
