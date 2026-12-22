"""Read an inventory CSV into service lines and the clues the model learns from."""

import csv
import math
from collections import Counter
from dataclasses import dataclass, field

STATUSES = {"lead": 1, "galvanized": 1, "non-lead": 0, "unknown": None}
CELLS = (2000, 500, 125)  # map squares in metres: district, neighbourhood, street
METRES_PER_DEGREE = 111_320


@dataclass
class Line:
    id: str
    found: int | None  # 1 = needs replacement, 0 = verified non-lead, None = unknown
    dug: str  # ISO date of verification, "" if never dug or undated
    year: int | None  # oldest-first baseline: first known year column
    row: dict
    lat: float | None = None
    lon: float | None = None
    clues: list[str] = field(default_factory=list)


def load(path, years=(), kinds=()):
    """Load lines. Only the columns named in `years` and `kinds` become clues."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = {"id", "status", *years, *kinds} - set(reader.fieldnames or ())
        if missing:
            raise ValueError(f"{path}: missing column(s): {', '.join(sorted(missing))}")
        lines = [_parse(row, n, years) for n, row in enumerate(reader, 2)]

    repeated = [i for i, n in Counter(l.id for l in lines).items() if n > 1]
    if repeated:
        raise ValueError(f"duplicate id {repeated[0]!r}: keep one row per service line")

    lats = [l.lat for l in lines if l.lat is not None]
    shrink = math.cos(math.radians(sum(lats) / len(lats))) if lats else 1
    for line in lines:
        line.clues = _clues(line, years, kinds, shrink)
    return lines


def _parse(row, n, years):
    status = (row["status"] or "").strip().lower()
    if status not in STATUSES:
        raise ValueError(f"row {n}: status {status!r} is not one of {', '.join(STATUSES)}")
    known = [y for y in (_year(row[c]) for c in years) if y]
    lat, lon = _number(row.get("lat")), _number(row.get("lon"))
    if lat is None or lon is None:
        lat = lon = None
    return Line(row["id"], STATUSES[status], (row.get("verified_on") or "")[:10],
                known[0] if known else None, row, lat, lon)


def _clues(line, years, kinds, shrink):
    clues = []
    for column in years:
        year = _year(line.row[column])
        clues.append(f"{column} {year // 5 * 5}-{year // 5 * 5 + 4}" if year else f"{column} not recorded")
    for column in kinds:
        clues.append(f"{column} {(line.row[column] or '').strip().lower() or 'not recorded'}")
    return clues + [cell(line, size, shrink) for size in CELLS if line.lat is not None]


def cell(line, size, shrink):
    x = line.lon * METRES_PER_DEGREE * shrink
    y = line.lat * METRES_PER_DEGREE
    return f"@{size}:{int(x // size)}:{int(y // size)}"


def _year(text):
    digits = (text or "").strip()[:4]
    return int(digits) if digits.isdigit() and 1700 <= int(digits) <= 2100 else None


def _number(text):
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None
