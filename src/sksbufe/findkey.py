"""Locate the AES key that decrypts a ``.sbu`` by scanning helper libraries.

The key is read from the user's own Kies libraries at runtime and confirmed by
trial-decrypting their backup; nothing is hard-coded here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from sksbufe import aes

_PRINTABLE = set(range(0x20, 0x7F)) | {9, 10, 13}
_TOKENS = (
    b"SQLite format 3",
    b"<?xml",
    b"BEGIN:VCARD",
    b"BEGIN:VCALENDAR",
    b"TestBlock",
    b"AddInfo",
    b"Internal:",
    b"CREATE TABLE",
)


@dataclass
class KeyCandidate:
    """A confirmed AES key with the score of its trial decryption."""

    key: bytes
    score: float
    preview: bytes


def _printable_ratio(data: bytes) -> float:
    """Fraction of ``data`` bytes that are printable ASCII or whitespace."""
    if not data:
        return 0.0
    return sum(c in _PRINTABLE for c in data) / len(data)


def _score(plaintext: bytes) -> float:
    """Score how structured a decrypted buffer looks (higher is better)."""
    s = _printable_ratio(plaintext)
    low = plaintext.lower()
    for token in _TOKENS:
        if token.lower() in low:
            s += 1.0
    return s


def gather_candidates(blobs: list[bytes], *, deep: bool = False) -> set[bytes]:
    """Collect candidate keys (16/24/32 bytes) from library byte blobs.

    Printable ASCII runs are always considered; ``deep`` additionally scans
    4-byte-aligned binary windows.
    """
    printable: set[bytes] = set()
    binary: set[bytes] = set()
    for data in blobs:
        for run in re.finditer(rb"[\x20-\x7e]{16,}", data):
            s = run.group()
            for klen in (16, 24, 32):
                for off in range(len(s) - klen + 1):
                    printable.add(s[off : off + klen])
        if deep:
            for klen in (16, 24, 32):
                for off in range(0, len(data) - klen + 1, 4):
                    binary.add(data[off : off + klen])
    return printable | binary


def sample_windows(data: bytes, size: int, span: int = 1536) -> list[bytes]:
    """Return a few byte windows spread across the (likely encrypted) data."""
    windows: list[bytes] = []
    for frac in (0.50, 0.62, 0.74, 0.86, 0.95):
        off = max(16, min(int(size * frac), size - span - 16))
        windows.append(data[off - 16 : off - 16 + span + 16])
    return windows


def _verify(key: bytes, windows: list[bytes]) -> tuple[float, bytes]:
    """Trial-decrypt windows with ``key`` and return the best score/plaintext."""
    best = 0.0
    best_pt = b""
    for win in windows:
        for phase in range(16):
            body = win[phase + 16 :]
            n = (len(body) // 16) * 16
            if n < 64:
                continue
            iv = win[phase : phase + 16]
            for plaintext in (aes.cbc_decrypt(body[:n], key, iv), aes.ecb_decrypt(body[:n], key)):
                sc = _score(plaintext)
                if sc > best:
                    best, best_pt = sc, plaintext
    return best, best_pt


def find_key(
    dll_paths: list[str | Path],
    sbu_path: str | Path,
    *,
    deep: bool = False,
    threshold: float = 0.75,
) -> list[KeyCandidate]:
    """Find keys from ``dll_paths`` confirmed against ``sbu_path``.

    Args:
        dll_paths: Library files to scan for embedded key material.
        sbu_path: The backup whose encrypted region confirms a candidate.
        deep: Also scan binary constants, not only printable strings.
        threshold: Minimum trial-decryption score to accept a candidate.

    Returns:
        Confirmed candidates, best score first.
    """
    blobs = [Path(p).read_bytes() for p in dll_paths]
    candidates = gather_candidates(blobs, deep=deep)
    sbu = Path(sbu_path).read_bytes()
    windows = sample_windows(sbu, len(sbu))
    found: list[KeyCandidate] = []
    for key in candidates:
        score, preview = _verify(key, windows)
        if score >= threshold:
            found.append(KeyCandidate(key=key, score=score, preview=preview[:160]))
    found.sort(key=lambda c: c.score, reverse=True)
    return found
