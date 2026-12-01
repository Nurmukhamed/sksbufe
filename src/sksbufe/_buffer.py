"""Shared byte-source type used across the carving helpers."""

from __future__ import annotations

import mmap

type ByteSource = bytes | bytearray | mmap.mmap
"""A readable, sliceable byte container exposing ``find`` (bytes or an mmap)."""
