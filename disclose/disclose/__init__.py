"""Disclose: check and add machine-readable AI labels on images.

    from disclose import scan_file
    finding = scan_file("hero.png")
    finding.verdict  # "labelled", "unlabelled", "conflict", ...
"""
from __future__ import annotations

from pathlib import Path

__version__ = "0.1.0"


def scan_file(path: str | Path):
    """Read one image and return a `signals.Finding`."""
    from .containers import read
    from .signals import inspect
    return inspect(str(path), read(Path(path).read_bytes()))
