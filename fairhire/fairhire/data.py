"""Read applicant CSVs and turn each row into a clean, typed record."""

import csv
from dataclasses import dataclass
from statistics import median

POSITIVE = {"1", "true", "t", "yes", "y", "selected", "hired", "advanced", "pass", "passed"}
NEGATIVE = {"0", "false", "f", "no", "n", "rejected", "not selected", "fail", "failed"}
UNKNOWN = {
    "", "unknown", "na", "n/a", "none", "null", "-", "?",
    "declined", "decline to state", "prefer not to say", "not disclosed",
}
INTERSECT = " × "


class InputError(ValueError):
    """Raised when the CSV cannot be audited as given."""


@dataclass(frozen=True)
class Record:
    groups: dict[str, str | None]  # dimension -> category (None = unknown)
    positive: bool                 # selected, or scored above the median


@dataclass(frozen=True)
class Dataset:
    records: list[Record]
    dimensions: list[str]
    mode: str          # "selection" or "scoring"
    dropped: int       # rows with a missing outcome / score
    cutoff: float | None = None  # median score in scoring mode


def _category(raw: str | None) -> str | None:
    value = (raw or "").strip()
    return None if value.lower() in UNKNOWN else value


def _outcome(raw: str, line: int) -> bool | None:
    value = (raw or "").strip().lower()
    if value in POSITIVE:
        return True
    if value in NEGATIVE:
        return False
    if value == "":
        return None
    raise InputError(f"line {line}: can't read outcome {raw!r} (use 1/0, yes/no, selected/rejected)")


def _score(raw: str, line: int) -> float | None:
    value = (raw or "").strip()
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        raise InputError(f"line {line}: score {raw!r} is not a number") from None


def load(
    path: str,
    groups: list[str],
    outcome: str | None = None,
    score: str | None = None,
    intersectional: bool = True,
) -> Dataset:
    """Load a CSV. Pass exactly one of `outcome` (binary) or `score` (numeric)."""
    if (outcome is None) == (score is None):
        raise InputError("choose exactly one of --outcome or --score")
    target = outcome or score

    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in [target, *groups] if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError(f"missing column(s): {', '.join(missing)}; found: {', '.join(reader.fieldnames or [])}")

        parsed, dropped = [], 0
        for line, row in enumerate(reader, start=2):
            value = _outcome(row[target], line) if outcome else _score(row[target], line)
            if value is None:
                dropped += 1
                continue
            parsed.append(({g: _category(row[g]) for g in groups}, value))

    if not parsed:
        raise InputError("no usable rows")

    # NYC LL144 scoring rate: share of a category scoring above the sample median.
    cutoff = median(v for _, v in parsed) if score else None
    dims = list(groups)
    if intersectional and len(groups) > 1:
        dims.append(INTERSECT.join(groups))

    records = []
    for cats, value in parsed:
        if len(dims) > len(groups):
            parts = [cats[g] for g in groups]
            cats[dims[-1]] = None if None in parts else INTERSECT.join(parts)
        records.append(Record(cats, value > cutoff if score else value))

    return Dataset(records, dims, "scoring" if score else "selection", dropped, cutoff)
