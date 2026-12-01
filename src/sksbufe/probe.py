"""Structural analysis of a ``.sbu`` file: signatures, entropy and a verdict."""

from __future__ import annotations

import math
import mmap
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from sksbufe._output import human
from sksbufe.filler import find_filler_start
from sksbufe.header import HeaderInfo, parse_header

SIGNATURES: dict[str, bytes] = {
    "ZIP (PK)": b"PK\x03\x04",
    "SQLite 3": b"SQLite format 3\x00",
    "JPEG/JFIF": b"\xff\xd8\xff\xe0",
    "JPEG/Exif": b"\xff\xd8\xff\xe1",
    "PNG": b"\x89PNG\r\n\x1a\n",
    "GIF": b"GIF8",
    "MP4/3GP (ftyp)": b"ftyp",
    "MP3 (ID3)": b"ID3",
    "OGG": b"OggS",
    "AndroidManifest": b"AndroidManifest.xml",
    "vCard": b"BEGIN:VCARD",
    "PDF": b"%PDF-",
}


@dataclass
class ProbeReport:
    """The outcome of :func:`probe`."""

    path: str
    size: int
    header: HeaderInfo
    filler_start: int
    signature_counts: dict[str, int] = field(default_factory=dict)
    mean_entropy: float = 0.0
    verdict: list[str] = field(default_factory=list)


def _entropy(block: bytes) -> float:
    """Return the Shannon entropy of ``block`` in bits per byte."""
    if not block:
        return 0.0
    counts = Counter(block)
    n = len(block)
    return -sum(v / n * math.log2(v / n) for v in counts.values())


def _count(mm: mmap.mmap, needle: bytes, end: int) -> int:
    """Count non-overlapping occurrences of ``needle`` in ``mm[:end]``."""
    total = 0
    i = mm.find(needle, 0, end)
    while i != -1:
        total += 1
        i = mm.find(needle, i + len(needle), end)
    return total


def probe(src: str | Path) -> ProbeReport:
    """Analyse the structure of a ``.sbu`` file.

    Args:
        src: Path to the ``.sbu`` file.

    Returns:
        A :class:`ProbeReport` with signature counts, mean entropy and a verdict.
    """
    src = Path(src)
    with src.open("rb") as fh, closing(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)) as mm:
        size = fh.seek(0, 2)
        header = parse_header(mm[: min(size, 256 * 1024)])
        filler_start = find_filler_start(mm, size)
        counts = {name: _count(mm, sig, filler_start) for name, sig in SIGNATURES.items()}
        samples = [_entropy(mm[off : off + 65536]) for off in range(0, filler_start, 1 << 20)]
        mean_entropy = sum(samples) / len(samples) if samples else 0.0

    verdict: list[str] = []
    if filler_start < size:
        verdict.append(
            f"Trailing padding from {filler_start:#x} "
            f"({human(size - filler_start)} of repeated filler)."
        )
    if counts["AndroidManifest"]:
        verdict.append(f"{counts['AndroidManifest']} APK manifests -> apps are stored.")
    if counts["SQLite 3"]:
        verdict.append(f"{counts['SQLite 3']} SQLite databases present.")
    if counts["JPEG/Exif"]:
        verdict.append(f"{counts['JPEG/Exif']} Exif JPEGs -> camera photos likely present.")
    if not verdict:
        verdict.append("No notable structures detected.")
    return ProbeReport(
        path=str(src),
        size=size,
        header=header,
        filler_start=filler_start,
        signature_counts=counts,
        mean_entropy=mean_entropy,
        verdict=verdict,
    )


def render_report(report: ProbeReport) -> str:
    """Render a :class:`ProbeReport` as a human-readable multi-line string."""
    lines = [
        f"File: {report.path}",
        f"Size: {report.size} ({human(report.size)})",
        f"Device: {report.header.model}  ({report.header.os_name}), IMEI {report.header.imei}",
        f"Apps in backup: {len(report.header.apps)}",
        f"Filler starts at: {report.filler_start:#x}",
        f"Mean entropy: {report.mean_entropy:.3f} bits/byte",
        "Signatures:",
    ]
    lines += [f"  {name:20} {count}" for name, count in report.signature_counts.items()]
    lines.append("Verdict:")
    lines += [f"  - {line}" for line in report.verdict]
    return "\n".join(lines)
