"""Carving of JPEG photographs from a ``.sbu`` backup."""

from __future__ import annotations

import mmap
from collections import Counter
from contextlib import closing
from pathlib import Path

from sksbufe import carvers
from sksbufe._output import write_unique
from sksbufe.filler import find_filler_start

_MIN_FULL = 50 * 1024


def carve_photos(src: str | Path, outdir: str | Path, min_full: int = _MIN_FULL) -> Counter[str]:
    """Carve JPEG images from ``src`` into ``outdir``.

    Images that carry Exif metadata or are at least ``min_full`` bytes go into
    ``outdir`` directly; smaller ones go to a ``thumbnails`` sub-folder. Embedded
    Exif thumbnails are not emitted separately and duplicates are skipped.

    Args:
        src: Path to the ``.sbu`` file.
        outdir: Destination directory.
        min_full: Size threshold distinguishing full images from thumbnails.

    Returns:
        A counter with ``photo``, ``thumb`` and ``dup`` totals.
    """
    src = Path(src)
    outdir = Path(outdir)
    thumbs = outdir / "thumbnails"
    counts: Counter[str] = Counter()
    seen: set[str] = set()
    with src.open("rb") as fh, closing(mmap.mmap(fh.fileno(), 0, access=mmap.ACCESS_READ)) as mm:
        size = fh.seek(0, 2)
        end = find_filler_start(mm, size)
        i = mm.find(b"\xff\xd8\xff", 0, end)
        while i != -1:
            if mm[i + 3] in carvers.JPEG_VALID_NEXT:
                stop, has_exif = carvers.jpeg_extent(mm, i, end)
                if stop and stop - i >= 1024:
                    data = mm[i:stop]
                    full = has_exif or len(data) >= min_full
                    folder = outdir if full else thumbs
                    kind = "photo" if full else "thumb"
                    if write_unique(folder, f"IMG_{i:012x}.jpg", data, seen):
                        counts[kind] += 1
                    else:
                        counts["dup"] += 1
                    i = mm.find(b"\xff\xd8\xff", stop, end)
                    continue
            i = mm.find(b"\xff\xd8\xff", i + 1, end)
    return counts
