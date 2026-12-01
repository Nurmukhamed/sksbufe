"""Tests for SMS/call-log/S Memo export."""

from __future__ import annotations

import csv
from pathlib import Path

from sksbufe.dbexport import export_databases


def test_export_databases(db_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "extracted"
    counts = export_databases(db_dir, out, tz_offset_hours=5)
    assert counts["sms"] == 5
    assert counts["calls"] == 6
    assert counts["smemo"] == 1

    with (out / "sms.csv").open(encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 5
    assert rows[0]["direction"] in {"inbox", "sent"}
    assert rows[0]["datetime"].startswith("2012-")

    with (out / "calls.csv").open(encoding="utf-8-sig") as fh:
        calls = list(csv.DictReader(fh))
    assert {c["type"] for c in calls} <= {"incoming", "outgoing", "missed"}
    assert (out / "smemo.txt").read_text(encoding="utf-8").strip()


def test_export_empty_dir(tmp_path: Path) -> None:
    empty = tmp_path / "db"
    empty.mkdir()
    counts = export_databases(empty, tmp_path / "out")
    assert counts == {}
