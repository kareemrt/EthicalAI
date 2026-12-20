"""Load a decisions CSV and turn each row into a simple Record.

A row needs at least one demographic column and either:
  * an outcome column (selected / not selected), or
  * a score column (selected = score above the sample median, the
    "scoring rate" definition used by NYC Local Law 144).
"""

from __future__ import annotations

import csv
import statistics
from dataclasses import dataclass, field
from typing import Optional

TRUE = {"1", "true", "t", "yes", "y", "selected", "hired", "pass", "approved", "accept", "accepted"}
FALSE = {"0", "false", "f", "no", "n", "rejected", "fail", "denied", "reject", "declined"}
UNKNOWN = "Unknown"


class DataError(ValueError):
    """Raised when the input file cannot be audited as given."""


@dataclass
class Record:
    groups: dict[str, str]          # attribute -> category, e.g. {"sex": "Female"}
    selected: bool                  # did the system give a favourable outcome?
    label: Optional[bool] = None    # ground truth ("was actually qualified"), optional


@dataclass
class Dataset:
    records: list[Record]
    attributes: list[str]
    mode: str                       # "outcome" or "score"
    threshold: Optional[float] = None
    has_labels: bool = False
    notes: list[str] = field(default_factory=list)


def parse_bool(value: str, column: str, line: int) -> bool:
    v = value.strip().lower()
    if v in TRUE:
        return True
    if v in FALSE:
        return False
    raise DataError(f"line {line}: cannot read {value!r} in column {column!r} as yes/no")


def load(path: str, attributes: list[str], outcome: str | None = None,
         score: str | None = None, label: str | None = None,
         threshold: float | None = None) -> Dataset:
    if bool(outcome) == bool(score):
        raise DataError("pass exactly one of --outcome or --score")

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        header = reader.fieldnames or []
        wanted = attributes + [c for c in (outcome, score, label) if c]
        missing = [c for c in wanted if c not in header]
        if missing:
            raise DataError(f"column(s) not found: {', '.join(missing)} (have: {', '.join(header)})")
        rows = list(reader)

    if not rows:
        raise DataError("the file has no data rows")

    notes: list[str] = []
    if score:
        try:
            scores = [float(r[score]) for r in rows]
        except ValueError as exc:
            raise DataError(f"non-numeric value in score column {score!r}: {exc}") from None
        if threshold is None:
            threshold = statistics.median(scores)
            notes.append(f"Selected = {score} above the sample median ({threshold:g}).")
        else:
            notes.append(f"Selected = {score} above {threshold:g}.")
        selected = [s > threshold for s in scores]
    else:
        selected = [parse_bool(r[outcome], outcome, i + 2) for i, r in enumerate(rows)]

    records = []
    for i, (row, sel) in enumerate(zip(rows, selected)):
        groups = {a: (row[a].strip() or UNKNOWN) for a in attributes}
        lab = parse_bool(row[label], label, i + 2) if label else None
        records.append(Record(groups, sel, lab))

    return Dataset(records, attributes, "score" if score else "outcome",
                   threshold, bool(label), notes)
