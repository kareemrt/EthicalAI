"""Loading rows and turning model outputs into yes/no decisions."""
from __future__ import annotations

import csv
from statistics import median

TRUE = {"1", "true", "yes", "y", "t", "selected", "hired", "approved", "accept", "pass"}
FALSE = {"0", "false", "no", "n", "f", "rejected", "denied", "decline", "fail"}
UNKNOWN = "(unknown)"


def load_csv(path: str) -> list[dict[str, str]]:
    """Read a CSV into a list of row dicts (header row required)."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def to_bool(value: str) -> bool:
    s = str(value).strip().lower()
    if s in TRUE:
        return True
    if s in FALSE:
        return False
    raise ValueError(f"not a yes/no value: {value!r}")


def binarize(values: list[str], threshold: float | None = None) -> tuple[list[bool], str]:
    """Return (decisions, description).

    * Yes/no style columns are used as-is.
    * Numeric scores are cut at ``threshold`` (score >= threshold), or, when no
      threshold is given, at the sample median (score > median) - the
      "scoring rate" definition used by NYC Local Law 144 bias audits.
    """
    try:
        if threshold is None:
            return [to_bool(v) for v in values], "binary decision"
    except ValueError:
        pass
    try:
        scores = [float(v) for v in values]
    except ValueError as exc:
        raise ValueError(f"prediction column is neither yes/no nor numeric ({exc})") from None
    if threshold is not None:
        return [s >= threshold for s in scores], f"score >= {threshold:g}"
    cut = median(scores)
    return [s > cut for s in scores], f"score > median ({cut:g})"


def group_key(row: dict[str, str], attrs: list[str]) -> str:
    """Group label for a row, e.g. 'Female' or 'Female × Black'."""
    parts = [(row.get(a) or "").strip() or UNKNOWN for a in attrs]
    return UNKNOWN if UNKNOWN in parts else " × ".join(parts)
