"""Parsing of the Samsung Kies ``.sbu`` header and its table of contents."""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

MAGIC = b"SBU_"


@dataclass
class AppEntry:
    """A single application recorded in the backup's table of contents."""

    label: str
    package: str
    file: str
    size: int
    origin: str
    kind: str
    path: str


@dataclass
class HeaderInfo:
    """Device and application metadata decoded from the ``.sbu`` header."""

    version: int
    header_len: int
    os_name: str
    imei: str
    model: str
    apps: list[AppEntry] = field(default_factory=list)


def _read_pstr(data: bytes, pos: int) -> tuple[str, int]:
    """Read a UTF-16LE Pascal string (1-byte length prefix) at ``pos``."""
    n = struct.unpack_from("<H", data, pos)[0]
    text = data[pos + 2 : pos + 2 + 2 * n].decode("utf-16-le", "replace")
    return text, pos + 2 + 2 * n


def parse_header(data: bytes) -> HeaderInfo:
    """Decode the header of a ``.sbu`` backup.

    Args:
        data: At least the first ~256 KiB of the file.

    Returns:
        The decoded :class:`HeaderInfo`.

    Raises:
        ValueError: If the ``SBU_`` magic is missing.
    """
    if data[:4] != MAGIC:
        msg = "not a Samsung Kies .sbu file (missing SBU_ magic)"
        raise ValueError(msg)
    version = struct.unpack_from("<H", data, 4)[0]
    header_len = struct.unpack_from("<I", data, 6)[0]
    pos = 10
    os_name, pos = _read_pstr(data, pos)
    imei, pos = _read_pstr(data, pos)
    model, pos = _read_pstr(data, pos)
    toc, _ = _read_pstr(data, pos)

    apps: list[AppEntry] = []
    for record in toc.split(";;"):
        parts = record.split(",;")
        if len(parts) < 7:
            continue
        path, fname, label, size, _flag, origin, kind = parts[:7]
        package = re.sub(r"-\d+\.apk$", "", fname)
        apps.append(
            AppEntry(
                label=label,
                package=package,
                file=fname,
                size=int(size) if size.isdigit() else 0,
                origin=origin,
                kind=kind,
                path=path,
            )
        )
    return HeaderInfo(
        version=version,
        header_len=header_len,
        os_name=os_name,
        imei=imei,
        model=model,
        apps=apps,
    )
