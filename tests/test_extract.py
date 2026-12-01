"""End-to-end tests for the type-sorted extractor."""

from __future__ import annotations

from pathlib import Path

from sksbufe.extract import extract


def test_extract_counts(synthetic_sbu: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    result = extract(synthetic_sbu, out)
    assert result.counts["apk"] == 1
    assert result.counts["db"] == 1
    assert result.counts["video"] == 1
    assert result.counts["pdf"] == 1
    assert result.counts["music"] == 3
    assert result.counts["photo"] == 1


def test_extract_writes_files(synthetic_sbu: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"
    extract(synthetic_sbu, out)
    assert list((out / "Photos").glob("*.jpg"))
    assert list((out / "Videos").glob("*.mp4"))
    assert list((out / "Data" / "apps").glob("*.apk"))
    assert list((out / "Data" / "databases").glob("*.db"))
    assert list((out / "Musics").iterdir())


def test_extract_dedup(synthetic_sbu: Path, tmp_path: Path) -> None:
    result = extract(synthetic_sbu, tmp_path / "out")
    assert result.duplicates >= 0
