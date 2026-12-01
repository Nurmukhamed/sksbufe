"""File-carving helpers that locate the extent of embedded files by signature.

Each ``*_extent`` function takes a byte source, the offset of a candidate file
start, and the usable size, and returns where the file ends (or ``None`` when the
candidate does not look like a valid file).
"""

from __future__ import annotations

import struct
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sksbufe._buffer import ByteSource

# --- MPEG audio (MP3) -------------------------------------------------------
_BITRATES: dict[tuple[int, int], list[int]] = {
    (1, 3): [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    (1, 2): [0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384],
    (1, 1): [0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448],
    (0, 1): [0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256],
    (0, 2): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
    (0, 3): [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
}
_SAMPLE_RATES: dict[int, list[int]] = {
    3: [44100, 48000, 32000],
    2: [22050, 24000, 16000],
    0: [11025, 12000, 8000],
}
_LAYER = {1: 3, 2: 2, 3: 1}


def mp3_frame(b1: int, b2: int, b3: int) -> tuple[int, tuple[int, int, int]] | None:
    """Parse an MPEG audio frame header.

    Returns:
        ``(frame_length, stream_key)`` or ``None`` when the bytes are not a valid
        frame header. ``stream_key`` identifies the version/layer/sample-rate so
        that consecutive frames can be checked for consistency.
    """
    if b1 != 0xFF or (b2 & 0xE0) != 0xE0:
        return None
    ver = (b2 >> 3) & 3
    layer = _LAYER.get((b2 >> 1) & 3)
    if ver == 1 or layer is None:
        return None
    bitrate_idx, sr_idx, pad = b3 >> 4, (b3 >> 2) & 3, (b3 >> 1) & 1
    if bitrate_idx in (0, 15) or sr_idx == 3:
        return None
    bitrate = _BITRATES[(1 if ver == 3 else 0, layer)][bitrate_idx] * 1000
    sample_rate = _SAMPLE_RATES[ver][sr_idx]
    if layer == 1:
        length = (12 * bitrate // sample_rate + pad) * 4
    elif layer == 3 and ver != 3:
        length = 72 * bitrate // sample_rate + pad
    else:
        length = 144 * bitrate // sample_rate + pad
    if length <= 4:
        return None
    return length, (ver, layer, sr_idx)


def mp3_extent(data: ByteSource, start: int, size: int, min_frames: int = 30) -> int | None:
    """Return the end offset of an ID3v2-tagged MP3 starting at ``start``."""
    head = data[start : start + 10]
    if len(head) < 10 or head[3] not in (2, 3, 4) or any(x & 0x80 for x in head[6:10]):
        return None
    tag = (head[6] << 21) | (head[7] << 14) | (head[8] << 7) | head[9]
    pos = start + 10 + tag + (10 if head[5] & 0x10 else 0)
    window = data[pos : pos + 65536]
    first: int | None = None
    key: tuple[int, int, int] | None = None
    for i in range(len(window) - 3):
        if window[i] != 0xFF:
            continue
        info = mp3_frame(window[i], window[i + 1], window[i + 2])
        if not info:
            continue
        nxt = pos + i + info[0]
        if nxt + 3 < size:
            info2 = mp3_frame(data[nxt], data[nxt + 1], data[nxt + 2])
            if info2 and info2[1] == info[1]:
                first, key = pos + i, info[1]
                break
    if first is None:
        return None
    pos, frames = first, 0
    while pos + 4 <= size:
        info = mp3_frame(data[pos], data[pos + 1], data[pos + 2])
        if not info or info[1] != key:
            break
        pos += info[0]
        frames += 1
    if frames < min_frames:
        return None
    pos = min(pos, size)
    if data[pos : pos + 3] == b"TAG":
        pos += 128
    return pos


# --- JPEG -------------------------------------------------------------------
JPEG_VALID_NEXT = set(range(0xE0, 0xF0)) | {0xDB, 0xC0, 0xC1, 0xC2, 0xC4, 0xDD, 0xFE, 0xC3}
_JPEG_SOF = (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)


def jpeg_extent(
    data: ByteSource, start: int, size: int, limit: int = 60 * 1024 * 1024
) -> tuple[int | None, bool]:
    """Walk JPEG markers from ``start``.

    Returns:
        ``(end_offset, has_exif)`` where ``end_offset`` is ``None`` when the data
        is not a complete JPEG. The marker walk steps over embedded Exif
        thumbnails so the real end-of-image is found.
    """
    pos = start + 2
    end_lim = min(size, start + limit)
    seen_sof = False
    has_exif = False
    while pos + 4 <= end_lim:
        if data[pos] != 0xFF:
            return None, False
        marker = data[pos + 1]
        if marker == 0xFF:
            pos += 1
            continue
        if marker == 0xD9:
            return (pos + 2, has_exif) if seen_sof else (None, False)
        if 0xD0 <= marker <= 0xD7 or marker == 0x01:
            pos += 2
            continue
        length = (data[pos + 2] << 8) | data[pos + 3]
        if length < 2:
            return None, False
        if marker == 0xE1 and data[pos + 4 : pos + 8] == b"Exif":
            has_exif = True
        if marker in _JPEG_SOF:
            seen_sof = True
        pos += 2 + length
        if marker == 0xDA:
            while True:
                j = data.find(b"\xff", pos, end_lim)
                if j < 0 or j + 1 >= end_lim:
                    return None, False
                nxt = data[j + 1]
                if nxt == 0x00 or 0xD0 <= nxt <= 0xD7:
                    pos = j + 2
                    continue
                pos = j
                break
    return None, False


# --- Ogg --------------------------------------------------------------------
def ogg_extent(data: ByteSource, start: int, size: int) -> int | None:
    """Return the end offset of an Ogg bitstream starting at ``start``."""
    pos = start
    while pos + 27 <= size and data[pos : pos + 4] == b"OggS":
        header_type = data[pos + 5]
        nsegs = data[pos + 26]
        segs = data[pos + 27 : pos + 27 + nsegs]
        if len(segs) < nsegs:
            return None
        pos = pos + 27 + nsegs + sum(segs)
        if header_type & 0x04:
            return pos
    return None


# --- MP4 / 3GP --------------------------------------------------------------
def mp4_extent(data: ByteSource, ftyp_pos: int, size: int) -> tuple[tuple[int, int] | None, bytes]:
    """Walk MP4/3GP boxes from a ``ftyp`` marker.

    Args:
        data: The byte source.
        ftyp_pos: Offset of the ``ftyp`` type field (the box starts 4 bytes before).
        size: Usable size.

    Returns:
        ``((start, end), brand)`` or ``(None, b"")`` when no valid box run is found.
    """
    start = ftyp_pos - 4
    if start < 0:
        return None, b""
    brand = bytes(data[ftyp_pos + 4 : ftyp_pos + 8])
    pos = start
    while pos + 8 <= size:
        box_size = struct.unpack_from(">I", bytes(data[pos : pos + 4]))[0]
        box_type = bytes(data[pos + 4 : pos + 8])
        if box_type == b"ftyp" and pos != start:
            break
        if not all(0x20 <= c < 0x7F for c in box_type):
            break
        if box_size == 1:
            box_size = struct.unpack_from(">Q", bytes(data[pos + 8 : pos + 16]))[0]
        elif box_size == 0:
            box_size = size - pos
        if box_size < 8 or pos + box_size > size:
            break
        pos += box_size
    if pos - start < 1024:
        return None, b""
    return (start, pos), brand


# --- ZIP / APK --------------------------------------------------------------
def zip_from_eocd(data: ByteSource, eocd: int, size: int) -> tuple[int, int] | None:
    """Resolve the full extent of a ZIP from its End-Of-Central-Directory record."""
    if data[eocd : eocd + 4] != b"PK\x05\x06":
        return None
    cd_size = struct.unpack_from("<I", bytes(data[eocd + 12 : eocd + 16]))[0]
    cd_ofs = struct.unpack_from("<I", bytes(data[eocd + 16 : eocd + 20]))[0]
    comment_len = struct.unpack_from("<H", bytes(data[eocd + 20 : eocd + 22]))[0]
    start = eocd - cd_size - cd_ofs
    if start < 0 or data[start : start + 4] != b"PK\x03\x04":
        return None
    end = eocd + 22 + comment_len
    return (start, end) if end <= size else None


# --- SQLite -----------------------------------------------------------------
def sqlite_extent(data: ByteSource, start: int, size: int) -> int | None:
    """Return the end offset of a SQLite 3 database using its header page count."""
    if data[start : start + 16] != b"SQLite format 3\x00":
        return None
    page_size = struct.unpack_from(">H", bytes(data[start + 16 : start + 18]))[0]
    page_size = 65536 if page_size == 1 else page_size
    if page_size < 512 or (page_size & (page_size - 1)):
        return None
    pages = struct.unpack_from(">I", bytes(data[start + 28 : start + 32]))[0]
    if pages == 0 or pages > 20_000_000:
        return None
    end = start + page_size * pages
    return end if end <= size else None


# --- PNG --------------------------------------------------------------------
def png_extent(
    data: ByteSource, start: int, size: int, limit: int = 50 * 1024 * 1024
) -> int | None:
    """Return the end offset of a PNG by walking its chunks from ``start``."""
    if data[start : start + 8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos = start + 8
    end_lim = min(size, start + limit)
    while pos + 12 <= end_lim:
        length = struct.unpack_from(">I", bytes(data[pos : pos + 4]))[0]
        ctype = bytes(data[pos + 4 : pos + 8])
        if not all(0x41 <= c <= 0x7A for c in ctype) or length > limit:
            return None
        pos += 12 + length
        if ctype == b"IEND":
            return pos
    return None
