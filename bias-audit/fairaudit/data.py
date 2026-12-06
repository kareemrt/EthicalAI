"""Loading decision logs from CSV into plain records."""

import csv
from statistics import median

TRUE = {"1", "true", "t", "yes", "y", "selected", "hired", "approved", "pass"}
FALSE = {"0", "false", "f", "no", "n", "rejected", "denied", "fail", ""}


def to_bool(value: str, column: str) -> bool:
    v = value.strip().lower()
    if v in TRUE:
        return True
    if v in FALSE:
        return False
    raise ValueError(f"column '{column}': cannot read {value!r} as yes/no")


def load_csv(path, groups, outcome=None, score=None, label=None):
    """Read a decision log.

    Each returned record is a dict with:
      groups   -> {attribute: category}
      selected -> bool   (the tool's decision)
      label    -> bool | None (ground truth, if provided)

    If `score` is given instead of `outcome`, a candidate counts as selected
    when their score is above the overall median — the "scoring rate" used
    for score-based tools under NYC Local Law 144.
    """
    if not (outcome or score):
        raise ValueError("provide an outcome column or a score column")

    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError(f"{path} has no data rows")

    needed = [*groups, outcome or score] + ([label] if label else [])
    missing = [c for c in needed if c not in rows[0]]
    if missing:
        raise ValueError(f"missing column(s): {', '.join(missing)}")

    cutoff = median(float(r[score]) for r in rows) if not outcome else None

    records = []
    for r in rows:
        records.append({
            "groups": {g: (r[g].strip() or "Unknown") for g in groups},
            "selected": to_bool(r[outcome], outcome) if outcome
                        else float(r[score]) > cutoff,
            "label": to_bool(r[label], label) if label else None,
        })
    return records
