"""fairaudit — a zero-dependency bias audit for automated decision tools.

Computes selection rates, impact ratios (the "four-fifths rule"), statistical
significance, and error-rate gaps across demographic groups and their
intersections, then renders a plain-text, Markdown, JSON, or HTML report.
"""

from .data import load_csv
from .metrics import Audit, GroupResult, audit

__all__ = ["load_csv", "audit", "Audit", "GroupResult"]
__version__ = "0.1.0"
