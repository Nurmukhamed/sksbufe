"""Tests for the signature-based carvers."""

from __future__ import annotations

from conftest import build_apk, build_jpeg, build_mp3, build_mp4, build_ogg, build_pdf, build_sqlite

from sksbufe import carvers


def test_jpeg_extent_skips_embedded_thumbnail() -> None:
    jpeg = build_jpeg(exif=True, scan=20000)
    blob = b"\x00" * 10 + jpeg + b"\x00" * 10
    end, has_exif = carvers.jpeg_extent(blob, 10, len(blob))
    assert has_exif
    assert end == 10 + len(jpeg)


def test_jpeg_extent_rejects_garbage() -> None:
    end, has_exif = carvers.jpeg_extent(b"\xff\xd8\xff\xff" + b"\x00" * 100, 0, 104)
    assert end is None
    assert has_exif is False


def test_mp3_extent() -> None:
    mp3 = build_mp3(frames=60)
    blob = mp3 + b"\x00" * 50
    assert carvers.mp3_extent(blob, 0, len(blob), min_frames=30) == len(mp3)


def test_mp3_extent_too_few_frames() -> None:
    mp3 = build_mp3(frames=5)
    assert carvers.mp3_extent(mp3, 0, len(mp3), min_frames=30) is None


def test_ogg_extent() -> None:
    ogg = build_ogg(pages=4, body=5000)
    blob = ogg + b"\x00" * 20
    assert carvers.ogg_extent(blob, 0, len(blob)) == len(ogg)


def test_mp4_extent_and_brand() -> None:
    mp4 = build_mp4(b"mp42", 4000)
    blob = mp4 + b"\x00" * 20
    extent, brand = carvers.mp4_extent(blob, 4, len(blob))
    assert extent == (0, len(mp4))
    assert brand == b"mp42"


def test_zip_from_eocd() -> None:
    apk = build_apk()
    blob = b"\x00" * 8 + apk + b"\x00" * 8
    eocd = blob.find(b"PK\x05\x06")
    assert carvers.zip_from_eocd(blob, eocd, len(blob)) == (8, 8 + len(apk))


def test_sqlite_extent(tmp_path) -> None:
    db = build_sqlite(tmp_path / "t.db")
    blob = db + b"\x00" * 100
    assert carvers.sqlite_extent(blob, 0, len(blob)) == len(db)


def test_pdf_shape() -> None:
    pdf = build_pdf()
    assert pdf.startswith(b"%PDF-")
    assert pdf.endswith(b"%%EOF")
