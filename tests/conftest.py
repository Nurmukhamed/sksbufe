"""Shared fixtures and synthetic-data builders for the test suite."""

from __future__ import annotations

import io
import sqlite3
import struct
import zipfile
from pathlib import Path

import pytest


def _seg(marker: int, payload: bytes) -> bytes:
    return bytes([0xFF, marker]) + struct.pack(">H", len(payload) + 2) + payload


def build_jpeg(*, exif: bool = True, scan: int = 20000) -> bytes:
    """Build a minimal but marker-valid JPEG, optionally with an Exif thumbnail."""
    out = b"\xff\xd8"
    if exif:
        thumb = (
            b"\xff\xd8"
            + _seg(0xDB, b"\x00" + b"\x10" * 64)
            + _seg(0xC0, b"\x08\x00\x08\x00\x08\x01\x01\x11\x00")
            + _seg(0xDA, b"\x01\x01\x00")
            + b"\x12\x34\xff\x00\x56"
            + b"\xff\xd9"
        )
        out += _seg(0xE1, b"Exif\x00\x00II*\x002012:09:25 14:01:05\x00" + thumb)
    out += _seg(0xDB, b"\x00" + b"\x08" * 64)
    out += _seg(0xC0, b"\x08\x04\x00\x04\x00\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01")
    out += _seg(0xC4, b"\x00" + b"\x01" * 16 + b"\x00")
    out += _seg(0xDA, b"\x03\x01\x00\x02\x11\x03\x11\x00\x3f\x00")
    out += (b"\xab\xcd\xef\x12" * scan).replace(b"\xff", b"\xfe")
    return out + b"\xff\xd9"


def build_mp3(frames: int = 520) -> bytes:
    """Build an ID3v2-tagged MPEG-1 Layer 3 stream with ``frames`` frames."""
    size = 10
    syncsafe = bytes([(size >> 21) & 127, (size >> 14) & 127, (size >> 7) & 127, size & 127])
    header = b"ID3\x03\x00\x00" + syncsafe + b"\x00" * 10
    frame = b"\xff\xfb\x90\x00" + (b"\x11" * 413)
    return header + frame * frames


def build_ogg(pages: int = 5, body: int = 60000) -> bytes:
    """Build an Ogg stream with ``pages`` pages, the last marked end-of-stream."""

    def page(header_type: int, seq: int, payload: bytes) -> bytes:
        full, rem = divmod(len(payload), 255)
        seg_table = bytes([255] * full + [rem])
        return (
            b"OggS"
            + bytes([0, header_type])
            + b"\x00" * 8
            + struct.pack("<I", 7)
            + struct.pack("<I", seq)
            + b"\x00\x00\x00\x00"
            + bytes([full + 1])
            + seg_table
            + payload
        )

    chunks = [page(2, 0, b"\x11" * body)]
    chunks += [page(0, k, b"\x22" * body) for k in range(1, pages - 1)]
    chunks.append(page(4, pages - 1, b"\x33" * body))
    return b"".join(chunks)


def build_mp4(brand: bytes = b"mp42", data_len: int = 300000) -> bytes:
    """Build a tiny ftyp/moov/mdat MP4 (or 3GP/M4A by ``brand``)."""
    ftyp = struct.pack(">I", 16) + b"ftyp" + brand + b"\x00\x00\x00\x00"
    moov = struct.pack(">I", 16) + b"moov" + b"\x00" * 8
    mdat = struct.pack(">I", 8 + data_len) + b"mdat" + b"\x11" * data_len
    return ftyp + moov + mdat


def build_apk() -> bytes:
    """Build a stored-ZIP APK containing a manifest, an inner JPEG and a dex."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as zf:
        zf.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00manifest" * 40)
        zf.writestr("res/icon.jpg", build_jpeg(exif=True, scan=4000))
        zf.writestr("classes.dex", b"dex\n035\x00" + b"\x00" * 20000)
    return buf.getvalue()


def build_pdf() -> bytes:
    """Build a tiny byte blob that starts with %PDF- and ends with %%EOF."""
    return b"%PDF-1.4\n" + b"body-content " * 400 + b"\n%%EOF"


def _pstr(text: str) -> bytes:
    encoded = text.encode("utf-16-le")
    return struct.pack("<H", len(text)) + encoded


def build_header(apps: list[tuple[str, str, int]]) -> bytes:
    """Build a valid ``.sbu`` header for the given ``(file, label, size)`` apps."""
    records = [
        rf"Internal:\backup\{fname},;{fname},;{label},;{size},;0,;download,;app"
        for fname, label, size in apps
    ]
    toc = ";;".join(records)
    body = _pstr("Android") + _pstr("353163058481168") + _pstr("GT-I9300;;GT-I9300") + _pstr(toc)
    return b"SBU_" + struct.pack("<H", 2) + struct.pack("<I", 10 + len(body)) + body


def build_sqlite(path: Path) -> bytes:
    """Create a SQLite DB with sms/calllog/PenMemo tables and return its bytes."""
    con = sqlite3.connect(str(path))
    base = 1348000000000
    con.execute("CREATE TABLE sms (date, address, type, body, read)")
    con.executemany(
        "INSERT INTO sms VALUES (?,?,?,?,?)",
        [(base + i * 1000, f"+7700{i}", 1 if i % 2 else 2, f"msg {i}", 1) for i in range(5)],
    )
    con.execute("CREATE TABLE calllog (date, number, name, type, duration)")
    con.executemany(
        "INSERT INTO calllog VALUES (?,?,?,?,?)",
        [(base + i * 2000, f"+7701{i}", f"name{i}", str(1 + i % 3), str(i * 10)) for i in range(6)],
    )
    con.execute("CREATE TABLE PenMemo (Title, Text, Content, CreateDate, Date)")
    con.execute(
        "INSERT INTO PenMemo VALUES (?,?,?,?,?)",
        ("note", "hello memo", None, base, base),
    )
    con.commit()
    con.close()
    return path.read_bytes()


@pytest.fixture
def synthetic_sbu(tmp_path: Path) -> Path:
    """Write a synthetic ``.sbu`` holding one of each kind and return its path."""
    gap = b"\x00" * 1000
    header = build_header([("com.whatsapp-1.apk", "WhatsApp", 6900000)])
    db_bytes = build_sqlite(tmp_path / "scratch.db")
    blob = (
        header
        + gap
        + build_jpeg(exif=True, scan=20000)
        + gap
        + build_mp3()
        + gap
        + build_ogg()
        + gap
        + build_mp4(b"mp42")
        + gap
        + build_mp4(b"M4A ")
        + gap
        + db_bytes
        + gap
        + build_apk()
        + gap
        + build_pdf()
    )
    path = tmp_path / "backup.sbu"
    path.write_bytes(blob)
    return path


@pytest.fixture
def db_dir(tmp_path: Path) -> Path:
    """Create a directory with a carved SQLite DB (sms/calllog/PenMemo)."""
    out = tmp_path / "databases"
    out.mkdir()
    build_sqlite(out / "db_0001.db")
    return out
