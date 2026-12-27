"""Command line: python -m lastbus before.zip after.zip --places places.csv --date 2026-03-04"""

import argparse
import csv
import sys
from pathlib import Path

from . import report
from .compare import Home, Place, compare, restore
from .gtfs import DAY, FeedError, load, parse_date, seconds
from .router import Near, Network


def read(path, make):
    with open(path, encoding="utf-8-sig", newline="") as f:
        items = []
        for row in csv.DictReader(f, skipinitialspace=True):
            try:
                items.append(make(row))
            except (KeyError, ValueError, TypeError, AttributeError) as e:
                raise FeedError(f"{path}, row {len(items) + 1}: bad or missing value ({e})")
    if not items:
        raise FeedError(f"{path}: no rows")
    return items


def point(row):
    lat, lon = float(row["lat"]), float(row["lon"])
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError(f"not a coordinate: {lat}, {lon}")
    return lat, lon


def place(row):
    start, end = seconds(row["arrive_by"]), seconds(row["leave_after"])
    return Place(row["name"], point(row), start, end + DAY if end < start else end)


def home(row):
    people = float(row.get("people") or 1)
    if not 0 <= people < float("inf"):
        raise ValueError(f"not a head count: {people}")
    return Home(row["name"], point(row), people)


def arguments(argv):
    p = argparse.ArgumentParser(prog="lastbus", description=(
        "Compare two GTFS timetables and show who can no longer get there and back."))
    p.add_argument("before", help="current GTFS feed (zip or folder)")
    p.add_argument("after", help="proposed GTFS feed (may be the same file, with --after-date)")
    p.add_argument("--places", required=True, help="CSV: name,lat,lon,arrive_by,leave_after")
    p.add_argument("--date", required=True, type=parse_date, help="day to check, YYYY-MM-DD")
    p.add_argument("--after-date", type=parse_date, help="day to use in the second feed")
    p.add_argument("--homes", help="CSV: name,lat,lon,people (default: every stop counts once)")
    p.add_argument("--max-minutes", type=float, default=90, help="longest leg, waits included")
    p.add_argument("--max-walk", type=float, default=10, help="longest single walk, minutes")
    p.add_argument("--restore", type=int, default=3, help="how many trips to suggest (0: none)")
    p.add_argument("--html", help="write a one-file report with maps")
    p.add_argument("--csv", help="write every home and place")
    args = p.parse_args(argv)
    if args.max_minutes <= 0 or args.max_walk <= 0:
        p.error("--max-minutes and --max-walk must be above zero")
    return args


def run(args):
    places = read(args.places, place)
    horizon = args.max_minutes * 60
    window = (min(p.arrive_by for p in places) - horizon,
              max(p.leave_after for p in places) + horizon)
    old = load(args.before, args.date, *window)
    new = load(args.after, args.after_date or args.date, *window)
    stops = old.names | new.names
    homes = read(args.homes, home) if args.homes else [Home(n, k) for k, n in stops.items()]
    unit = "people" if args.homes else "stops"

    near = Near(stops, args.max_walk)
    before, after = Network(old.trips, near, horizon), Network(new.trips, near, horizon)
    rows = compare(before, after, homes, places)
    fixes = restore(rows, before, after, lambda trips: Network(trips, near, horizon), args.restore)

    print(report.text(rows, fixes, unit))
    if args.html:
        page = report.html(rows, fixes, unit, "Who loses the trip there and back")
        Path(args.html).write_text(page, encoding="utf-8")
    if args.csv:
        report.write_csv(args.csv, rows)


def main(argv=None):
    try:
        run(arguments(argv))
    except (FeedError, OSError) as e:
        sys.exit(f"lastbus: {e}")


if __name__ == "__main__":
    main()
