"""Small helpers for writing carved files to disk without duplicates."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path


def human(n: float) -> str:
    """Format a byte count as a short human-readable string."""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f}{unit}"
        n /= 1024
    return f"{n:.1f}TB"


def safe_name(name: str, max_len: int = 90) -> str:
    """Sanitise ``name`` for use as a file name."""
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name or "").strip()
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned[:max_len] or "file"


def write_unique(folder: Path, name: str, data: bytes, seen: set[str]) -> bool:
    """Write ``data`` into ``folder`` as ``name``, skipping exact duplicates.

    Args:
        folder: Destination directory (created if missing).
        name: Preferred file name; a numeric suffix is added on collision.
        data: File content.
        seen: Set of SHA-1 digests already written; updated in place.

    Returns:
        ``True`` if the file was written, ``False`` if it duplicated an entry.
    """
    digest = hashlib.sha1(data).hexdigest()
    if digest in seen:
        return False
    seen.add(digest)
    folder.mkdir(parents=True, exist_ok=True)
    stem = Path(name).stem
    suffix = Path(name).suffix
    target = folder / name
    k = 2
    while target.exists():
        target = folder / f"{stem}_{k}{suffix}"
        k += 1
    target.write_bytes(data)
    return True
