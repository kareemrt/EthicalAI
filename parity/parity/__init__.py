"""Parity: a zero-dependency bias audit for automated decisions."""

from .metrics import Audit, GroupResult, Report, audit
from .data import load_csv

__all__ = ["audit", "load_csv", "Audit", "GroupResult", "Report"]
__version__ = "0.1.0"
