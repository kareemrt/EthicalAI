"""Read the trips that run around one date from a GTFS feed (zip or folder).

Stops are keyed by coordinates, not by stop_id, so two feeds can be compared
even when the agency renumbered its stops in between.
"""

import csv
import io
import zipfile
from collections import defaultdict
from contextlib import contextmanager
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from typing import NamedTuple

DAY = 86400
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class FeedError(ValueError):
    """The feed or an input file cannot be used as given."""


class Call(NamedTuple):
    """A vehicle calling at a stop. Times are seconds after midnight of the chosen date."""
    stop: tuple
    arr: float
    dep: float
    board: bool
    alight: bool


class Trip(NamedTuple):
    route: str
    headsign: str
    calls: tuple


class Feed(NamedTuple):
    names: dict  # (lat, lon) -> stop name
    trips: list


@lru_cache(maxsize=None)
def seconds(text):
    """'7:05' or '25:10:00' to seconds. Hours past 24 mean the next day."""
    parts = [int(p) for p in text.strip().split(":")]
    if len(parts) not in (2, 3) or min(parts) < 0 or max(parts[1:]) > 59:
        raise ValueError(f"not a time: {text!r}")
    return parts[0] * 3600 + parts[1] * 60 + (parts[2] if len(parts) == 3 else 0)


def load(path, day, start, end):
    """Load every trip that overlaps [start, end], in seconds relative to `day`."""
    source = _Source(path)
    # A night bus at 00:30 belongs to yesterday's service, so look at the neighbours too.
    running = {d: _services(source, day + timedelta(d)) for d in (-1, 0, 1)}
    if not running[0]:
        raise FeedError(f"{path}: no service on {day}. Does the feed cover that date?")

    stops, names = {}, {}
    for row in source.rows("stops.txt"):
        if row.get("stop_lat", "").strip() and row.get("stop_lon", "").strip():
            key = round(float(row["stop_lat"]), 5), round(float(row["stop_lon"]), 5)
            stops[row["stop_id"]] = key
            names.setdefault(key, row.get("stop_name", "").strip() or row["stop_id"])

    routes = {r["route_id"]: r.get("route_short_name", "").strip()
              or r.get("route_long_name", "").strip() or r["route_id"]
              for r in source.rows("routes.txt")}
    wanted = set().union(*running.values())
    info = {r["trip_id"]: (routes.get(r["route_id"], r["route_id"]),
                           r.get("trip_headsign", "").strip(), r["service_id"])
            for r in source.rows("trips.txt") if r["service_id"] in wanted}

    repeats = defaultdict(list)
    for r in source.rows("frequencies.txt", required=False):
        repeats[r["trip_id"]] += range(
            seconds(r["start_time"]), seconds(r["end_time"]), int(r["headway_secs"]))

    trips = []
    for trip_id, calls in _stop_times(source, info, stops):
        route, headsign, service = info[trip_id]
        first = calls[0].dep
        shifts = [t - first for t in repeats[trip_id]] if trip_id in repeats else [0]
        for offset, services in running.items():
            if service not in services:
                continue
            for shift in shifts:
                by = shift + offset * DAY
                if calls[-1].arr + by >= start and first + by <= end:
                    moved = tuple(c._replace(arr=c.arr + by, dep=c.dep + by) for c in calls)
                    trips.append(Trip(route, headsign, moved))
    used = {c.stop for t in trips for c in t.calls}
    return Feed({k: n for k, n in names.items() if k in used}, trips)


def _services(source, day):
    """The service_ids running on a date: the weekly calendar, then its exceptions."""
    stamp, running = day.strftime("%Y%m%d"), set()
    for r in source.rows("calendar.txt", required=False):
        if r["start_date"] <= stamp <= r["end_date"] and r[WEEKDAYS[day.weekday()]] == "1":
            running.add(r["service_id"])
    for r in source.rows("calendar_dates.txt", required=False):
        if r["date"] == stamp:
            (running.add if r["exception_type"] == "1" else running.discard)(r["service_id"])
    return running


def _stop_times(source, info, stops):
    """Yield (trip_id, calls) with calls in order and missing times filled in."""
    raw = defaultdict(list)
    with source.open("stop_times.txt") as lines:
        reader = csv.reader(lines)  # this file is huge; plain rows are much faster than dicts
        column = {name.strip(): i for i, name in enumerate(next(reader))}
        trip, stop, order, arr, dep = (column[c] for c in (
            "trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"))
        pickup, dropoff = column.get("pickup_type"), column.get("drop_off_type")
        for row in reader:
            if row and row[trip] in info and row[stop] in stops:
                a, d = row[arr].strip(), row[dep].strip()
                raw[row[trip]].append((
                    int(row[order]), stops[row[stop]],
                    seconds(a or d) if a or d else None, seconds(d or a) if a or d else None,
                    pickup is None or row[pickup] != "1",
                    dropoff is None or row[dropoff] != "1"))
    for trip_id, rows in raw.items():
        rows.sort(key=lambda r: r[0])
        timed = [i for i, r in enumerate(rows) if r[2] is not None]
        if len(timed) < 2:
            continue
        rows = rows[timed[0]:timed[-1] + 1]
        calls = [Call(*r[1:]) for r in rows]
        timed = [i - timed[0] for i in timed]
        for a, b in zip(timed, timed[1:]):  # spread untimed stops evenly between timed ones
            for i in range(a + 1, b):
                t = calls[a].dep + (calls[b].arr - calls[a].dep) * (i - a) / (b - a)
                calls[i] = calls[i]._replace(arr=t, dep=t)
        yield trip_id, calls


class _Source:
    """The text files of a feed, from a zip or a folder."""

    def __init__(self, path):
        self.path = Path(path)
        if self.path.is_dir():
            self.files = {p.name for p in self.path.iterdir()}
        elif zipfile.is_zipfile(self.path):
            with zipfile.ZipFile(self.path) as z:
                self.files = set(z.namelist())
        else:
            raise FeedError(f"{path}: not a GTFS zip or folder")

    @contextmanager
    def open(self, name):
        if name not in self.files:
            raise FeedError(f"{self.path}: {name} is missing")
        if self.path.is_dir():
            with open(self.path / name, encoding="utf-8-sig", newline="") as f:
                yield f
        else:
            with zipfile.ZipFile(self.path) as z, z.open(name) as f:
                yield io.TextIOWrapper(f, encoding="utf-8-sig", newline="")

    def rows(self, name, required=True):
        if not required and name not in self.files:
            return
        with self.open(name) as f:
            yield from csv.DictReader(f, skipinitialspace=True)


def parse_date(text):
    return date.fromisoformat(text)
