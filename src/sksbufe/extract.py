"""Type-sorted extraction of a ``.sbu`` backup into a directory tree."""

from __future__ import annotations

import bisect
import mmap
from collections import Counter
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

from sksbufe import carvers
from sksbufe._output import write_unique
from sksbufe.filler import find_filler_start

_MIN_PHOTO = 50 * 1024
_MIN_AUDIO = 200 * 1024
_MIN_VIDEO = 200 * 1024


@dataclass
class ExtractResult:
    """Counts and byte totals produced by :func:`extract`."""

    counts: Counter[str] = field(default_factory=Counter)
    bytes_by: Counter[str] = field(default_factory=Counter)

    @property
    def duplicates(self) -> int:
        """Number of exact-duplicate files skipped."""
        return self.counts.get("dup", 0)


_LAYOUT = {
    "music": ("Musics",),
    "photo": ("Photos",),
    "video": ("Videos",),
    "apk": ("Data", "apps"),
    "db": ("Data", "databases"),
    "pdf": ("Data", "docs"),
}


def extract(src: str | Path, outdir: str | Path) -> ExtractResult:
    """Extract media, apps, databases and documents from ``src`` into ``outdir``.

    APKs are carved as whole ZIP archives first; standalone media and databases
    that fall inside an APK's byte range are skipped so app resources are not
    extracted individually.

    Args:
        src: Path to the ``.sbu`` file.
        outdir: Destination directory; the layout sub-folders are created inside.

    Returns:
        An :class:`ExtractResult` with per-category counts and sizes.
    """
    src = Path(src)
    outdir = Path(outdir)
    folders = {kind: outdir.joinpath(*parts) for kind, parts in _LAYOUT.items()}
    result = ExtractResult()
    seen: set[str] = set()

    def save(kind: str, data: bytes, name: str) -> None:
        if write_unique(folders[kind], name, data, seen):
            result.counts[kind] += 1
            result.bytes_by[kind] += len(data)
        else:
            result.counts["dup"] += 1

    with src.open("rb") as fh, closing(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)) as mm:
        size = fh.seek(0, 2)
        end = find_filler_start(mm, size)
        apk_ranges = _extract_apks(mm, end, save)
        starts = [a for a, _ in apk_ranges]

        def in_apk(off: int) -> bool:
            k = bisect.bisect_right(starts, off) - 1
            return k >= 0 and apk_ranges[k][0] <= off < apk_ranges[k][1]

        _extract_by_signature(mm, end, in_apk, save)
    return result


def _extract_apks(mm: mmap.mmap, end: int, save) -> list[tuple[int, int]]:  # noqa: ANN001
    """Carve whole APK archives and return their (start, end) byte ranges."""
    ranges: list[tuple[int, int]] = []
    i = mm.find(b"PK\x05\x06", 0, end)
    while i != -1:
        extent = carvers.zip_from_eocd(mm, i, end)
        if extent:
            s, e = extent
            data = mm[s:e]
            if b"AndroidManifest.xml" in data[: min(len(data), 5_000_000)]:
                save("apk", data, f"app_{s:012x}.apk")
                ranges.append((s, e))
        i = mm.find(b"PK\x05\x06", i + 1, end)
    ranges.sort()
    return ranges


def _extract_by_signature(mm: mmap.mmap, end: int, in_apk, save) -> None:  # noqa: ANN001
    """Carve SQLite DBs, photos, audio, video and PDFs outside APK ranges."""
    i = mm.find(b"SQLite format 3\x00", 0, end)
    while i != -1:
        if not in_apk(i):
            stop = carvers.sqlite_extent(mm, i, end)
            if stop:
                save("db", mm[i:stop], f"db_{i:012x}.db")
        i = mm.find(b"SQLite format 3\x00", i + 1, end)

    i = mm.find(b"\xff\xd8\xff", 0, end)
    while i != -1:
        if not in_apk(i) and mm[i + 3] in carvers.JPEG_VALID_NEXT:
            stop, has_exif = carvers.jpeg_extent(mm, i, end)
            if stop and (has_exif or stop - i >= _MIN_PHOTO):
                save("photo", mm[i:stop], f"IMG_{i:012x}.jpg")
                i = mm.find(b"\xff\xd8\xff", stop, end)
                continue
        i = mm.find(b"\xff\xd8\xff", i + 1, end)

    for tag in (b"ID3\x02", b"ID3\x03", b"ID3\x04"):
        i = mm.find(tag, 0, end)
        while i != -1:
            if not in_apk(i):
                stop = carvers.mp3_extent(mm, i, end)
                if stop and stop - i >= _MIN_AUDIO:
                    save("music", mm[i:stop], f"track_{i:012x}.mp3")
            i = mm.find(tag, i + 1, end)

    i = mm.find(b"OggS", 0, end)
    while i != -1:
        if not in_apk(i):
            stop = carvers.ogg_extent(mm, i, end)
            if stop and stop - i >= _MIN_AUDIO:
                save("music", mm[i:stop], f"audio_{i:012x}.ogg")
                i = mm.find(b"OggS", stop, end)
                continue
        i = mm.find(b"OggS", i + 1, end)

    i = mm.find(b"ftyp", 0, end)
    while i != -1:
        if not in_apk(i):
            extent, brand = carvers.mp4_extent(mm, i, end)
            if extent and extent[1] - extent[0] >= _MIN_VIDEO:
                s, e = extent
                if brand[:3] == b"M4A":
                    save("music", mm[s:e], f"media_{s:012x}.m4a")
                else:
                    save("video", mm[s:e], f"media_{s:012x}.mp4")
                i = mm.find(b"ftyp", e, end)
                continue
        i = mm.find(b"ftyp", i + 1, end)

    i = mm.find(b"%PDF-", 0, end)
    while i != -1:
        if not in_apk(i):
            stop = mm.find(b"%%EOF", i, i + 50_000_000)
            if stop > 0:
                save("pdf", mm[i : stop + 5], f"doc_{i:012x}.pdf")
        i = mm.find(b"%PDF-", i + 1, end)
