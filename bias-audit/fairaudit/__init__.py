"""fairaudit — a dependency-free disparate-impact auditor for automated decisions."""
from __future__ import annotations

from .data import Record, intersection_name, load
from .metrics import Audit, GroupResult, audit

__version__ = "0.1.0"
__all__ = ["Audit", "GroupResult", "Record", "audit", "load", "run"]


def run(path: str, attributes: list[str], *, outcome: str | None = None, score: str | None = None,
        label: str | None = None, intersect: bool = True) -> list[Audit]:
    """Load a CSV and audit every attribute (plus their intersection)."""
    records = load(path, attributes, outcome=outcome, score=score, label=label, intersect=intersect)
    keys = list(attributes)
    if intersect and len(attributes) > 1:
        keys.append(intersection_name(attributes))
    return [audit(records, k) for k in keys]
