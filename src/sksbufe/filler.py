"""Detection of the repeated padding block that tails some ``.sbu`` backups."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sksbufe._buffer import ByteSource

_PERIOD = 0x20000


def find_filler_start(
    data: ByteSource, size: int, period: int = _PERIOD, step: int = 16 * 1024 * 1024
) -> int:
    """Find where the trailing repeated-filler block begins.

    Some Kies backups pad the file to a large size by repeating a single block.
    Everything from the returned offset to the end is padding, not real data.

    Args:
        data: The byte source.
        size: Total size of the file.
        period: Repeat period to probe (default 128 KiB).
        step: Coarse scan stride (smaller finds shorter filler regions).

    Returns:
        The offset where the filler starts, or ``size`` if there is no filler.
    """
    probe_len = min(4096, period)

    def is_filler(off: int) -> bool:
        return (
            off + 2 * period <= size
            and data[off : off + probe_len] == data[off + period : off + period + probe_len]
        )

    off = 0
    start = size
    while off < size - 2 * period:
        if is_filler(off):
            start = off
            break
        off += step
    if start < size:
        fine = min(65536, step)
        back = max(0, start - step)
        while back < start:
            if is_filler(back):
                start = back
                break
            back += fine
    return start
