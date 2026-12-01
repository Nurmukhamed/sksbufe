"""Tests for the structural probe."""

from __future__ import annotations

from pathlib import Path

from sksbufe.probe import probe, render_report


def test_probe_reports_structures(synthetic_sbu: Path) -> None:
    report = probe(synthetic_sbu)
    assert report.size > 0
    assert report.header.imei == "353163058481168"
    assert report.signature_counts["AndroidManifest"] >= 1
    assert report.signature_counts["SQLite 3"] >= 1
    text = render_report(report)
    assert "Verdict:" in text
    assert "IMEI" in text
