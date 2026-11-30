"""Convenience root entry point so `python main.py` works out of the box."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from burgerbyte.bot import build_application, main  # noqa: E402

__all__ = ["build_application", "main"]

if __name__ == "__main__":
    main()
