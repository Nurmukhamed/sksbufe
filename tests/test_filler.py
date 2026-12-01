"""Tests for repeated-filler detection."""

from __future__ import annotations

import os

from sksbufe.filler import find_filler_start


def test_detects_repeated_tail() -> None:
    period = 4096
    block = os.urandom(period)
    real = os.urandom(10000)
    data = real + block * 6
    start = find_filler_start(data, len(data), period=period, step=period)
    assert len(real) <= start < len(data)
    assert data[start : start + period] == data[start + period : start + 2 * period]


def test_no_filler_returns_size() -> None:
    data = os.urandom(50000)
    assert find_filler_start(data, len(data), period=4096, step=4096) == len(data)
