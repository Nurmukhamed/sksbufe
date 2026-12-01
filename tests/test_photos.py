"""Tests for photo carving."""

from __future__ import annotations

from pathlib import Path

from conftest import build_jpeg

from sksbufe.photos import carve_photos


def test_carve_photos_splits_full_and_thumbnail(tmp_path: Path) -> None:
    full = build_jpeg(exif=True, scan=20000)
    small = build_jpeg(exif=False, scan=2000)
    sbu = tmp_path / "p.sbu"
    sbu.write_bytes(b"\x00" * 20 + full + b"\x00" * 20 + small + b"\x00" * 20)
    out = tmp_path / "photos"
    counts = carve_photos(sbu, out, min_full=50 * 1024)
    assert counts["photo"] == 1
    assert counts["thumb"] == 1
    assert list(out.glob("*.jpg"))
    assert list((out / "thumbnails").glob("*.jpg"))
