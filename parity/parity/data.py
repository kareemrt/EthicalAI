"""Load decision records from CSV into a simple, uniform shape."""

import csv
from dataclasses import dataclass
from statistics import median

TRUTHY = {"1", "true", "t", "yes", "y", "selected", "hired", "approved", "accepted", "pass", "advance"}
MISSING = {"", "na", "n/a", "nan", "null", "none", "unknown", "?"}


@dataclass(frozen=True)
class Record:
    groups: dict          # attribute -> category, or None when unknown
    selected: bool        # the automated decision (or "scored above median")
    label: object = None  # optional ground truth: True / False / None


def _is_missing(value):
    return value is None or value.strip().lower() in MISSING


def _truthy(value, positive):
    return value.strip().lower() in positive


def load_csv(path, groups, outcome=None, score=None, label=None, positive=None):
    """Read a CSV of decisions.

    groups   -- column names holding demographic categories (e.g. ["sex", "race"])
    outcome  -- column with the binary decision (selected / rejected)
    score    -- alternatively, a numeric score column; "selected" then means the
                score is above the sample median (the NYC Local Law 144 "scoring rate")
    label    -- optional ground-truth column (was the person actually qualified?)
    positive -- values counted as a positive outcome; defaults to common truthy words

    Returns (records, mode) where mode is "outcome" or "score".
    """
    if (outcome is None) == (score is None):
        raise ValueError("Provide exactly one of an outcome column or a score column.")
    positive = {p.strip().lower() for p in positive} if positive else TRUTHY

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        needed = [*groups, outcome or score, *([label] if label else [])]
        missing_cols = [c for c in needed if c not in (reader.fieldnames or [])]
        if missing_cols:
            raise ValueError(f"Column(s) not found in {path}: {', '.join(missing_cols)}")
        raw = list(reader)

    if score is not None:
        values = [float(r[score]) for r in raw if not _is_missing(r[score])]
        if not values:
            raise ValueError(f"Score column '{score}' has no numeric values.")
        cut = median(values)
        raw = [r for r in raw if not _is_missing(r[score])]
        decide = lambda r: float(r[score]) > cut
    else:
        raw = [r for r in raw if not _is_missing(r[outcome])]
        decide = lambda r: _truthy(r[outcome], positive)

    records = [
        Record(
            groups={g: (None if _is_missing(r[g]) else r[g].strip()) for g in groups},
            selected=decide(r),
            label=None if not label or _is_missing(r[label]) else _truthy(r[label], positive),
        )
        for r in raw
    ]
    return records, ("score" if score is not None else "outcome")
