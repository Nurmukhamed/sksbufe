"""Tests for the pure-Python AES implementation."""

from __future__ import annotations

import pytest

from sksbufe import aes

_PLAINTEXT = bytes.fromhex("00112233445566778899aabbccddeeff")
_VECTORS = [
    ("000102030405060708090a0b0c0d0e0f", "69c4e0d86a7b0430d8cdb78070b4c55a"),
    ("000102030405060708090a0b0c0d0e0f1011121314151617", "dda97ca4864cdfe06eaf70a0ec0d7191"),
    (
        "000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f",
        "8ea2b7ca516745bfeafc49904b496089",
    ),
]


@pytest.mark.parametrize(("key_hex", "ct_hex"), _VECTORS)
def test_ecb_decrypt_known_vectors(key_hex: str, ct_hex: str) -> None:
    key = bytes.fromhex(key_hex)
    assert aes.ecb_decrypt(bytes.fromhex(ct_hex), key) == _PLAINTEXT


@pytest.mark.parametrize(("key_hex", "ct_hex"), _VECTORS)
def test_block_roundtrip(key_hex: str, ct_hex: str) -> None:
    key = bytes.fromhex(key_hex)
    words, nr = aes.expand_key(key)
    enc = aes.encrypt_block(_PLAINTEXT, words, nr)
    assert enc == bytes.fromhex(ct_hex)
    assert aes.decrypt_block(enc, words, nr) == _PLAINTEXT


def test_cbc_roundtrip() -> None:
    key = bytes(range(16))
    iv = bytes(range(16, 32))
    plaintext = b"sixteen bytes!!!" * 4
    cipher = aes.cbc_encrypt(plaintext, key, iv)
    assert cipher != plaintext
    assert aes.cbc_decrypt(cipher, key, iv) == plaintext
