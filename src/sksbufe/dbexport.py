"""Export SMS, call-log and S Memo content from carved SQLite databases."""

from __future__ import annotations

import csv
import sqlite3
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

_SMS_TYPE = {1: "inbox", 2: "sent", 3: "draft", 4: "outbox", 5: "failed", 6: "queued"}
_CALL_TYPE = {
    1: "incoming",
    2: "outgoing",
    3: "missed",
    4: "voicemail",
    5: "rejected",
    6: "blocked",
}


def _fmt_time(value: object, tz_offset_hours: int) -> str:
    """Format an Android epoch timestamp (seconds or milliseconds) as local time."""
    try:
        ms = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ""
    if ms <= 0:
        return ""
    seconds = ms / 1000 if ms > 10**12 else float(ms)
    tz = timezone(timedelta(hours=tz_offset_hours))
    return datetime.fromtimestamp(seconds, tz).strftime("%Y-%m-%d %H:%M:%S")


def _has_table(con: sqlite3.Connection, table: str) -> bool:
    """Return whether ``table`` exists in the database."""
    row = con.execute(
        "SELECT count(*) FROM sqlite_master WHERE type='table' AND name=?", (table,)
    ).fetchone()
    return bool(row[0])


def _find_db(db_dir: Path, table: str) -> Path | None:
    """Return the first ``*.db`` under ``db_dir`` that contains ``table``."""
    for path in sorted(db_dir.glob("*.db")):
        with sqlite3.connect(str(path)) as con:
            if _has_table(con, table):
                return path
    return None


def _as_int(value: object) -> int:
    """Best-effort conversion of a cell (possibly stored as text) to ``int``."""
    try:
        return int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0


def export_databases(
    db_dir: str | Path, out_dir: str | Path, tz_offset_hours: int = 0
) -> Counter[str]:
    """Export SMS, call-log and S Memo content to CSV/text files.

    Args:
        db_dir: Directory containing carved ``*.db`` SQLite files.
        out_dir: Directory where the readable exports are written.
        tz_offset_hours: Offset applied to timestamps (the phone's local zone).

    Returns:
        A counter with ``sms``, ``calls`` and ``smemo`` row totals.
    """
    db_dir = Path(db_dir)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    counts: Counter[str] = Counter()

    sms_db = _find_db(db_dir, "sms")
    if sms_db is not None:
        counts["sms"] = _export_sms(sms_db, out_dir, tz_offset_hours)
    calls_db = _find_db(db_dir, "calllog")
    if calls_db is not None:
        counts["calls"] = _export_calls(calls_db, out_dir, tz_offset_hours)
    memo_db = _find_db(db_dir, "PenMemo")
    if memo_db is not None:
        counts["smemo"] = _export_smemo(memo_db, out_dir, tz_offset_hours)
    return counts


def _export_sms(db: Path, out_dir: Path, tz: int) -> int:
    """Write ``sms.csv`` from an Android telephony database."""
    with sqlite3.connect(str(db)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT date, address, type, body, read FROM sms ORDER BY date"
        ).fetchall()
    with (out_dir / "sms.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(["datetime", "direction", "address", "body", "read"])
        for r in rows:
            writer.writerow(
                [
                    _fmt_time(r["date"], tz),
                    _SMS_TYPE.get(_as_int(r["type"]), str(r["type"])),
                    r["address"] or "",
                    (r["body"] or "").replace("\r", " "),
                    "yes" if r["read"] else "no",
                ]
            )
    return len(rows)


def _export_calls(db: Path, out_dir: Path, tz: int) -> int:
    """Write ``calls.csv`` from an Android call-log database."""
    with sqlite3.connect(str(db)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute(
            "SELECT date, number, name, type, duration FROM calllog ORDER BY date"
        ).fetchall()
    with (out_dir / "calls.csv").open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(["datetime", "type", "number", "name", "duration_sec"])
        for r in rows:
            writer.writerow(
                [
                    _fmt_time(r["date"], tz),
                    _CALL_TYPE.get(_as_int(r["type"]), str(r["type"])),
                    r["number"] or "",
                    r["name"] or "",
                    _as_int(r["duration"]),
                ]
            )
    return len(rows)


def _export_smemo(db: Path, out_dir: Path, tz: int) -> int:
    """Write ``smemo.txt`` from a Samsung S Memo database."""
    with sqlite3.connect(str(db)) as con:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT Title, Text, Content, CreateDate, Date FROM PenMemo").fetchall()
    with (out_dir / "smemo.txt").open("w", encoding="utf-8") as fh:
        for r in rows:
            when = _fmt_time(r["CreateDate"] or r["Date"], tz)
            fh.write(f"--- {r['Title'] or '(untitled)'}  [{when}] ---\n")
            body = r["Text"] or r["Content"] or ""
            fh.write(f"{body}\n\n")
    return len(rows)
