"""Tests for the AES key finder."""

from __future__ import annotations

import os
from pathlib import Path

from sksbufe import aes
from sksbufe.findkey import find_key, gather_candidates


def test_gather_candidates_lengths() -> None:
    blob = b"\x00" * 10 + b"ABCDEFGHIJKLMNOP" + b"\x00" * 10
    cands = gather_candidates([blob])
    assert b"ABCDEFGHIJKLMNOP" in cands
    assert all(len(c) in (16, 24, 32) for c in cands)


def test_find_key_recovers_known_key(tmp_path: Path) -> None:
    key = b"TEST_KEY_1234567"
    plaintext = (
        b"SQLite format 3\x00"
        + b"\x00" * 2000
        + b"BEGIN:VCARD\r\nFN:Example\r\nEND:VCARD\r\n" * 4000
    )
    plaintext += b"\x00" * (-len(plaintext) % 16)
    sbu = tmp_path / "enc.sbu"
    sbu.write_bytes(aes.cbc_encrypt(plaintext, key, bytes(16)))

    dll = tmp_path / "crypto.dll"
    dll.write_bytes(
        os.urandom(2000)
        + b"CRijndael\x00"
        + os.urandom(300)
        + b"DECOY_AAAAAAAAAA\x00"
        + os.urandom(300)
        + key
        + b"\x00"
        + os.urandom(2000)
    )

    found = find_key([dll], sbu, threshold=0.75)
    assert found
    assert found[0].key == key
