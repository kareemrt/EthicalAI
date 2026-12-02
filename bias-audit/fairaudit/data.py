"""Load decision logs from CSV into simple, typed records."""
from __future__ import annotations

import csv
from dataclasses import dataclass
from statistics import median
from typing import Iterable

TRUTHY = {"1", "true", "yes", "y", "t", "selected", "hired", "approved", "pass", "accept", "accepted"}
SEP = " · "  # joins values of intersectional groups, e.g. "Female · Black"


@dataclass(frozen=True)
class Record:
    groups: dict[str, str]          # attribute -> group value (incl. intersections)
    selected: bool                  # did the system pick / advance / approve this person?
    qualified: bool | None = None   # optional ground truth, enables error-rate metrics


def intersection_name(attributes: Iterable[str]) -> str:
    return " × ".join(attributes)


def load(
    path: str,
    attributes: list[str],
    outcome: str | None = None,
    score: str | None = None,
    label: str | None = None,
    intersect: bool = True,
) -> list[Record]:
    """Read a CSV of decisions.

    Supply either `outcome` (a yes/no column) or `score` (numeric). For scores,
    "selected" means scoring above the median — the *scoring rate* used by
    NYC Local Law 144 audits of automated employment decision tools.
    """
    if bool(outcome) == bool(score):
        raise ValueError("Provide exactly one of --outcome or --score")

    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path} has no data rows")

    missing = [c for c in [*attributes, outcome, score, label] if c and c not in rows[0]]
    if missing:
        raise ValueError(f"Column(s) not found: {', '.join(missing)}. Available: {', '.join(rows[0])}")

    if score:
        values = [float(r[score]) for r in rows]
        cut = median(values)
        picks = [v > cut for v in values]
    else:
        picks = [_truthy(r[outcome]) for r in rows]

    combo = intersection_name(attributes)
    records = []
    for row, picked in zip(rows, picks):
        groups = {a: row[a].strip() or "(unknown)" for a in attributes}
        if intersect and len(attributes) > 1:
            groups[combo] = SEP.join(groups[a] for a in attributes)
        qualified = _truthy(row[label]) if label and row[label].strip() else None
        records.append(Record(groups, picked, qualified))
    return records


def _truthy(value: str) -> bool:
    return value.strip().lower() in TRUTHY
