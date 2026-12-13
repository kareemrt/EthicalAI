"""Load a decisions CSV and turn it into labels + boolean outcomes."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from .metrics import UNKNOWN, median_split

TRUTHY = {"1", "true", "yes", "y", "t", "selected", "hired", "pass", "approved", "accept"}
FALSY = {"0", "false", "no", "n", "f", "rejected", "denied", "fail", "decline", ""}


@dataclass
class Dataset:
    rows: list[dict[str, str]]
    outcomes: list[bool]
    mode: str  # "selection" or "scoring"

    def labels(self, attrs: list[str]) -> list[str]:
        """Group label per row; several attrs form an intersection."""
        out = []
        for row in self.rows:
            parts = [(row.get(a) or "").strip() for a in attrs]
            out.append(UNKNOWN if not all(parts) else " × ".join(parts))
        return out


def parse_bool(value: str, line: int) -> bool:
    v = value.strip().lower()
    if v in TRUTHY:
        return True
    if v in FALSY:
        return False
    raise ValueError(f"line {line}: can't read outcome {value!r} as yes/no")


def load(path: str | Path, outcome: str | None = None, score: str | None = None) -> Dataset:
    if bool(outcome) == bool(score):
        raise ValueError("Pass exactly one of --outcome or --score.")
    with open(path, newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise ValueError(f"{path} has no data rows.")
    col = outcome or score
    if col not in rows[0]:
        raise ValueError(f"Column {col!r} not found. Columns: {', '.join(rows[0])}")

    if outcome:
        outs = [parse_bool(r[col], i + 2) for i, r in enumerate(rows)]
        return Dataset(rows, outs, "selection")

    try:
        scores = [float(r[col]) for r in rows]
    except ValueError as e:
        raise ValueError(f"Score column {col!r} must be numeric: {e}") from None
    return Dataset(rows, median_split(scores), "scoring")
