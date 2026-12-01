"""A small dependency-free AES implementation (ECB/CBC decryption).

Used by :mod:`sksbufe.findkey` to trial-decrypt candidate keys. It supports
128/192/256-bit keys and is correctness-oriented rather than fast.
"""

from __future__ import annotations

SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16"
)
INV_SBOX = [0] * 256
for _i, _v in enumerate(SBOX):
    INV_SBOX[_v] = _i


def _xtime_mul(a: int, b: int) -> int:
    """Multiply two bytes in GF(2**8)."""
    r = 0
    for _ in range(8):
        if b & 1:
            r ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return r


_M9 = bytes(_xtime_mul(i, 9) for i in range(256))
_M11 = bytes(_xtime_mul(i, 11) for i in range(256))
_M13 = bytes(_xtime_mul(i, 13) for i in range(256))
_M14 = bytes(_xtime_mul(i, 14) for i in range(256))
_M2 = bytes(_xtime_mul(i, 2) for i in range(256))
_M3 = bytes(_xtime_mul(i, 3) for i in range(256))


def expand_key(key: bytes) -> tuple[list[list[int]], int]:
    """Expand an AES key into round keys.

    Args:
        key: A 16, 24, or 32 byte key.

    Returns:
        A tuple of the expanded key words and the number of rounds.
    """
    nk = len(key) // 4
    nr = nk + 6
    words = [list(key[4 * i : 4 * i + 4]) for i in range(nk)]
    rcon = 1
    for i in range(nk, 4 * (nr + 1)):
        t = list(words[i - 1])
        if i % nk == 0:
            t = t[1:] + t[:1]
            t = [SBOX[b] for b in t]
            t[0] ^= rcon
            rcon = _xtime_mul(rcon, 2)
        elif nk > 6 and i % nk == 4:
            t = [SBOX[b] for b in t]
        words.append([words[i - nk][j] ^ t[j] for j in range(4)])
    return words, nr


def _add_round_key(state: list[list[int]], words: list[list[int]], rnd: int) -> None:
    """XOR the round key into the state in place."""
    for c in range(4):
        wc = words[rnd * 4 + c]
        for r in range(4):
            state[r][c] ^= wc[r]


def decrypt_block(block: bytes, words: list[list[int]], nr: int) -> bytes:
    """Decrypt a single 16-byte block with pre-expanded round keys."""
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]
    _add_round_key(s, words, nr)
    for rnd in range(nr - 1, 0, -1):
        for r in range(1, 4):
            s[r] = s[r][-r:] + s[r][:-r]
        for r in range(4):
            for c in range(4):
                s[r][c] = INV_SBOX[s[r][c]]
        _add_round_key(s, words, rnd)
        for c in range(4):
            a0, a1, a2, a3 = s[0][c], s[1][c], s[2][c], s[3][c]
            s[0][c] = _M14[a0] ^ _M11[a1] ^ _M13[a2] ^ _M9[a3]
            s[1][c] = _M9[a0] ^ _M14[a1] ^ _M11[a2] ^ _M13[a3]
            s[2][c] = _M13[a0] ^ _M9[a1] ^ _M14[a2] ^ _M11[a3]
            s[3][c] = _M11[a0] ^ _M13[a1] ^ _M9[a2] ^ _M14[a3]
    for r in range(1, 4):
        s[r] = s[r][-r:] + s[r][:-r]
    for r in range(4):
        for c in range(4):
            s[r][c] = INV_SBOX[s[r][c]]
    _add_round_key(s, words, 0)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def encrypt_block(block: bytes, words: list[list[int]], nr: int) -> bytes:
    """Encrypt a single 16-byte block with pre-expanded round keys."""
    s = [[block[c * 4 + r] for c in range(4)] for r in range(4)]
    _add_round_key(s, words, 0)
    for rnd in range(1, nr):
        for r in range(4):
            for c in range(4):
                s[r][c] = SBOX[s[r][c]]
        for r in range(1, 4):
            s[r] = s[r][r:] + s[r][:r]
        for c in range(4):
            a0, a1, a2, a3 = s[0][c], s[1][c], s[2][c], s[3][c]
            s[0][c] = _M2[a0] ^ _M3[a1] ^ a2 ^ a3
            s[1][c] = a0 ^ _M2[a1] ^ _M3[a2] ^ a3
            s[2][c] = a0 ^ a1 ^ _M2[a2] ^ _M3[a3]
            s[3][c] = _M3[a0] ^ a1 ^ a2 ^ _M2[a3]
        _add_round_key(s, words, rnd)
    for r in range(4):
        for c in range(4):
            s[r][c] = SBOX[s[r][c]]
    for r in range(1, 4):
        s[r] = s[r][r:] + s[r][:r]
    _add_round_key(s, words, nr)
    return bytes(s[r][c] for c in range(4) for r in range(4))


def cbc_encrypt(plaintext: bytes, key: bytes, iv: bytes) -> bytes:
    """Encrypt ``plaintext`` with AES-CBC. Its length must be a multiple of 16."""
    words, nr = expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(plaintext), 16):
        block = bytes(a ^ b for a, b in zip(plaintext[i : i + 16], prev))
        enc = encrypt_block(block, words, nr)
        out += enc
        prev = enc
    return bytes(out)


def cbc_decrypt(ciphertext: bytes, key: bytes, iv: bytes) -> bytes:
    """Decrypt ``ciphertext`` with AES-CBC. Length is truncated to 16-byte blocks."""
    words, nr = expand_key(key)
    out = bytearray()
    prev = iv
    for i in range(0, len(ciphertext) - 15, 16):
        block = bytes(ciphertext[i : i + 16])
        dec = decrypt_block(block, words, nr)
        out += bytes(d ^ p for d, p in zip(dec, prev))
        prev = block
    return bytes(out)


def ecb_decrypt(ciphertext: bytes, key: bytes) -> bytes:
    """Decrypt ``ciphertext`` with AES-ECB. Length is truncated to 16-byte blocks."""
    words, nr = expand_key(key)
    out = bytearray()
    for i in range(0, len(ciphertext) - 15, 16):
        out += decrypt_block(bytes(ciphertext[i : i + 16]), words, nr)
    return bytes(out)
