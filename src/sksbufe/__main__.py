"""Command-line entry point (``python -m sksbufe`` / ``sksbufe``)."""

from __future__ import annotations

import sys

from sksbufe.cli import main

__all__ = ["main"]

if __name__ == "__main__":
    sys.exit(main())
