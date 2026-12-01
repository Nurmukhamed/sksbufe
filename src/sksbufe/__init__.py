"""Samsung Kies SBU File Extractor.

A dependency-free toolkit for inspecting Samsung Kies ``.sbu`` backups and
carving their contents (media, apps, databases, e-books) back out.
"""

from __future__ import annotations

from sksbufe.header import AppEntry, HeaderInfo, parse_header

__version__ = "0.0.1"

__all__ = ["AppEntry", "HeaderInfo", "__version__", "parse_header"]
