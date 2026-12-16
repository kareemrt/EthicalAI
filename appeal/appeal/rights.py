"""The rights catalogue: loading, matching, and response-clock arithmetic.

All legal content lives in data/rights.json so it can be reviewed and
corrected without touching code. This module only reads it.
"""
from __future__ import annotations

import calendar
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "rights.json"


@lru_cache(maxsize=1)
def catalogue() -> dict:
    """Return the parsed catalogue (cached; the file is read once)."""
    with DATA.open(encoding="utf-8") as fh:
        return json.load(fh)


def all_rights() -> list[dict]:
    return catalogue()["rights"]


def get(right_id: str) -> dict:
    for right in all_rights():
        if right["id"] == right_id:
            return right
    known = ", ".join(r["id"] for r in all_rights())
    raise KeyError(f"unknown right '{right_id}'. Known: {known}")


def region_covers(right_region: str, where: str) -> bool:
    """A right for 'us' also covers someone in 'us-ca'; 'us-ca' does not cover 'us-co'."""
    return where == right_region or where.startswith(right_region + "-")


def match(where: str | None = None, about: str | None = None) -> list[dict]:
    """Rights that apply in a region (`where`) to a kind of decision (`about`)."""
    found = []
    for right in all_rights():
        if where and not region_covers(right["region"], where):
            continue
        if about and "*" not in right["domains"] and about not in right["domains"]:
            continue
        found.append(right)
    return found


def add_period(start: date, n: int, unit: str) -> date:
    """Add `n` days or calendar months to `start`.

    Months follow the GDPR reading of "one month": the same day next month,
    clamped to the month's last day (31 Jan + 1 month = 28/29 Feb).
    """
    if unit == "day":
        return start + timedelta(days=n)
    if unit == "month":
        month_index = start.month - 1 + n
        year, month = start.year + month_index // 12, month_index % 12 + 1
        day = min(start.day, calendar.monthrange(year, month)[1])
        return date(year, month, day)
    raise ValueError(f"unknown unit '{unit}'")


def due_date(right: dict, sent: date) -> date:
    clock = right["clock"]
    return add_period(sent, clock["n"], clock["unit"])


def clock_text(right: dict) -> str:
    """Short human label such as '1 month' or '30 days'."""
    n, unit = right["clock"]["n"], right["clock"]["unit"]
    return f"{n} {unit}{'' if n == 1 else 's'}"
