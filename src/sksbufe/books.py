"""Extraction of e-books (EPUB and FB2) from a ``.sbu`` backup."""

from __future__ import annotations

import io
import mmap
import re
import zipfile
from collections import Counter
from contextlib import closing
from pathlib import Path

from sksbufe import carvers
from sksbufe._output import safe_name, write_unique


def _epub_title(data: bytes) -> str | None:
    """Return ``Author - Title`` read from an EPUB's OPF metadata, if available."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError):
        return None
    opf = [n for n in zf.namelist() if n.endswith(".opf")]
    if not opf:
        return None
    xml = zf.read(opf[0]).decode("utf-8", "replace")
    title = re.search(r"<dc:title[^>]*>(.*?)</dc:title>", xml, re.DOTALL | re.IGNORECASE)
    author = re.search(r"<dc:creator[^>]*>(.*?)</dc:creator>", xml, re.DOTALL | re.IGNORECASE)
    t = title.group(1).strip() if title else ""
    a = author.group(1).strip() if author else ""
    return safe_name(f"{a} - {t}" if a and t else t) if t else None


def _fb2_title(data: bytes) -> str | None:
    """Return ``Author - Title`` read from an FB2 document, honouring its encoding."""
    head = data[:300]
    enc_match = re.search(rb'encoding=["\']([\w-]+)["\']', head)
    enc = enc_match.group(1).decode("ascii", "replace").lower() if enc_match else "utf-8"
    if enc in ("windows-1251", "cp1251", "win-1251"):
        enc = "cp1251"
    elif enc in ("utf-8", "utf8", ""):
        enc = "utf-8"

    def dec(raw: bytes) -> str:
        try:
            return raw.decode(enc, "replace")
        except LookupError:
            return raw.decode("utf-8", "replace")

    seg = data[:400_000]
    title = re.search(rb"<book-title>(.*?)</book-title>", seg, re.DOTALL)
    author = re.search(rb"<author>(.*?)</author>", seg, re.DOTALL)
    first = last = ""
    if author:
        first_m = re.search(rb"<first-name>(.*?)</first-name>", author.group(1), re.DOTALL)
        last_m = re.search(rb"<last-name>(.*?)</last-name>", author.group(1), re.DOTALL)
        first = dec(first_m.group(1)).strip() if first_m else ""
        last = dec(last_m.group(1)).strip() if last_m else ""
    t = dec(title.group(1)).strip() if title else ""
    a = f"{first} {last}".strip()
    name = f"{a} - {t}" if a and t else t
    return safe_name(name) if name else None


def extract_books(src: str | Path, outdir: str | Path) -> Counter[str]:
    """Extract EPUB and FB2 books (including FB2 inside ZIPs) into ``outdir``.

    Args:
        src: Path to the ``.sbu`` file.
        outdir: Destination directory.

    Returns:
        A counter with ``epub``, ``fb2`` and ``dup`` totals.
    """
    src = Path(src)
    outdir = Path(outdir)
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    with src.open("rb") as fh, closing(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)) as mm:
        size = fh.seek(0, 2)
        i = mm.find(b"PK\x05\x06", 0, size)
        while i != -1:
            extent = carvers.zip_from_eocd(mm, i, size)
            if extent:
                s, e = extent
                _handle_zip(mm[s:e], s, outdir, seen, counts)
            i = mm.find(b"PK\x05\x06", i + 1, size)

        i = mm.find(b"<FictionBook", 0, size)
        while i != -1:
            xml_start = mm.rfind(b"<?xml", max(0, i - 300), i)
            start = xml_start if xml_start >= 0 else i
            stop = mm.find(b"</FictionBook>", i, i + 80_000_000)
            if stop > 0:
                data = mm[start : stop + 14]
                name = _fb2_title(data) or f"fb2_{start:012x}"
                if write_unique(outdir, name + ".fb2", data, seen):
                    counts["fb2"] += 1
                else:
                    counts["dup"] += 1
            i = mm.find(b"<FictionBook", i + 1, size)
    return counts


def _handle_zip(
    data: bytes, offset: int, outdir: Path, seen: set[str], counts: Counter[str]
) -> None:
    """Save an EPUB directly, or extract FB2 members from a generic ZIP."""
    if b"application/epub+zip" in data[:3000]:
        name = _epub_title(data) or f"book_{offset:012x}"
        if write_unique(outdir, name + ".epub", data, seen):
            counts["epub"] += 1
        else:
            counts["dup"] += 1
        return
    try:
        zf = zipfile.ZipFile(io.BytesIO(data))
    except (zipfile.BadZipFile, OSError):
        return
    for member in zf.namelist():
        if not member.lower().endswith(".fb2"):
            continue
        try:
            inner = zf.read(member)
        except (zipfile.BadZipFile, OSError, RuntimeError):
            continue
        name = _fb2_title(inner) or safe_name(Path(member).stem)
        if write_unique(outdir, name + ".fb2", inner, seen):
            counts["fb2"] += 1
        else:
            counts["dup"] += 1
