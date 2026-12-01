"""Tests for the command-line interface."""

from __future__ import annotations

from pathlib import Path

import pytest

from sksbufe.cli import main


def test_version() -> None:
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_requires_command() -> None:
    with pytest.raises(SystemExit):
        main([])


def test_probe_command(synthetic_sbu: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["probe", str(synthetic_sbu)]) == 0
    assert "Verdict" in capsys.readouterr().out


def test_apps_command(synthetic_sbu: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["apps", str(synthetic_sbu)]) == 0
    assert "WhatsApp" in capsys.readouterr().out


def test_extract_command(synthetic_sbu: Path, tmp_path: Path) -> None:
    assert main(["extract", str(synthetic_sbu), str(tmp_path / "o")]) == 0


def test_photos_command(synthetic_sbu: Path, tmp_path: Path) -> None:
    assert main(["photos", str(synthetic_sbu), str(tmp_path / "p")]) == 0


def test_books_command(synthetic_sbu: Path, tmp_path: Path) -> None:
    assert main(["books", str(synthetic_sbu), str(tmp_path / "b")]) == 0


def test_export_db_command(db_dir: Path, tmp_path: Path) -> None:
    assert main(["export-db", str(db_dir), str(tmp_path / "e"), "--tz", "5"]) == 0
