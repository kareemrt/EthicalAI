"""Load trip logs and group them into working sessions.

A *trip* is one paid job (a ride, a delivery). A *session* is a run of trips
with short gaps between them: the time you were out working. The gaps inside
a session are unpaid waiting time — the part of the job platforms don't pay for.
"""
from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

REQUIRED = ("start", "end", "pay")


@dataclass(frozen=True)
class Trip:
    start: datetime
    end: datetime
    pay: float                  # what the platform paid you, excluding tips
    tips: float = 0.0
    miles: float = 0.0
    fare: float | None = None   # what the customer was charged, if you know it

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60


@dataclass(frozen=True)
class Session:
    trips: tuple[Trip, ...]

    @property
    def start(self) -> datetime:
        return self.trips[0].start

    @property
    def span_min(self) -> float:
        end = max(t.end for t in self.trips)
        return (end - self.start).total_seconds() / 60

    @property
    def engaged_min(self) -> float:
        """Minutes spent on at least one job. Overlapping (stacked) jobs count once."""
        total, cur_start, cur_end = 0.0, None, None
        for t in self.trips:  # trips are sorted by start
            if cur_end is None or t.start > cur_end:
                if cur_end is not None:
                    total += (cur_end - cur_start).total_seconds()
                cur_start, cur_end = t.start, t.end
            else:
                cur_end = max(cur_end, t.end)
        total += (cur_end - cur_start).total_seconds()
        return total / 60

    @property
    def waiting_min(self) -> float:
        return self.span_min - self.engaged_min


class TripError(ValueError):
    """A problem in the input file, with the line it came from."""


def _money(text: str) -> float:
    return float(text.strip().replace("$", "").replace(",", "") or 0)


def _time(text: str) -> datetime:
    # Keep the local wall-clock time and drop any UTC offset, so weeks and
    # sessions follow the worker's own day even when exports mix formats.
    return datetime.fromisoformat(text.strip().replace("Z", "+00:00")).replace(tzinfo=None)


def parse_row(row: dict[str, str]) -> Trip:
    get = lambda k: (row.get(k) or "").strip()
    trip = Trip(
        start=_time(get("start")),
        end=_time(get("end")),
        pay=_money(get("pay")),
        tips=_money(get("tips")),
        miles=float(get("miles") or 0),
        fare=_money(get("fare")) if get("fare") else None,
    )
    if trip.end <= trip.start:
        raise ValueError("end must be after start")
    if min(trip.pay, trip.tips, trip.miles) < 0:
        raise ValueError("pay, tips and miles cannot be negative")
    return trip


def load(path: str | Path) -> list[Trip]:
    """Read a CSV of trips. Required columns: start, end, pay."""
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        cols = {c.strip().lower() for c in reader.fieldnames or ()}
        missing = [c for c in REQUIRED if c not in cols]
        if missing:
            raise TripError(f"{path}: missing column(s): {', '.join(missing)}")
        trips = []
        for line, row in enumerate(reader, start=2):
            row = {(k or "").strip().lower(): v for k, v in row.items()}
            try:
                trips.append(parse_row(row))
            except ValueError as exc:
                raise TripError(f"{path}, line {line}: {exc}") from None
    if not trips:
        raise TripError(f"{path}: no trips found")
    return sorted(trips, key=lambda t: t.start)


def sessionize(trips: list[Trip], max_gap_min: float = 45) -> list[Session]:
    """Split sorted trips into sessions wherever the gap exceeds `max_gap_min`."""
    gap = timedelta(minutes=max_gap_min)
    sessions: list[list[Trip]] = []
    latest_end = None
    for t in trips:
        if latest_end is None or t.start - latest_end > gap:
            sessions.append([])
            latest_end = t.end
        sessions[-1].append(t)
        latest_end = max(latest_end, t.end)
    return [Session(tuple(s)) for s in sessions]
