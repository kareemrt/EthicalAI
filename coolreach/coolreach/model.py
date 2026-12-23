"""Inputs: areas where people live, sites where a centre is or could be, and who can walk where."""

import csv
import math
from dataclasses import dataclass

EARTH_RADIUS_M = 6_371_000


class InputError(ValueError):
    """A problem in the user's file, worded so they can fix it."""


@dataclass(frozen=True)
class Area:
    id: str
    group: str  # district, village, ward: the unit fairness is judged on
    lat: float
    lon: float
    people: float  # how many people at risk live here


@dataclass(frozen=True)
class Site:
    id: str
    name: str
    lat: float
    lon: float
    open: bool  # already running, as opposed to a candidate


def walk_metres(a, b, detour):
    """Great-circle distance, stretched by `detour` because streets are not straight lines."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat, dlon = lat2 - lat1, math.radians(b.lon - a.lon)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h)) * detour


def reach_table(areas, sites, walk, detour):
    """For each site, the set of area indexes whose centre is within `walk` metres on foot."""
    return [
        frozenset(i for i, area in enumerate(areas) if walk_metres(area, site, detour) <= walk)
        for site in sites
    ]


def load_areas(path):
    return _load(path, ("id", "group", "lat", "lon", "people"), lambda row: Area(
        row["id"], row["group"], _coord(row, "lat", 90), _coord(row, "lon", 180), _people(row)))


def load_sites(path):
    return _load(path, ("id", "name", "lat", "lon", "open"), lambda row: Site(
        row["id"], row["name"], _coord(row, "lat", 90), _coord(row, "lon", 180), _yes_no(row)))


def _load(path, columns, build):
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError(f"{path}: missing column(s) {', '.join(missing)}")
        items, seen = [], set()
        for row in reader:
            row = {key: (row[key] or "").strip() for key in columns}
            try:
                item = build(row)
                if not item.id or item.id in seen:
                    raise InputError(f"id {item.id!r} is empty or repeated")
            except InputError as err:
                raise InputError(f"{path}, line {reader.line_num}: {err}") from None
            seen.add(item.id)
            items.append(item)
    if not items:
        raise InputError(f"{path}: no rows")
    return items


def _number(row, key):
    try:
        value = float(row[key])
    except ValueError:
        value = math.nan
    if not math.isfinite(value):
        raise InputError(f"{key} {row[key]!r} is not a number")
    return value


def _coord(row, key, limit):
    value = _number(row, key)
    if abs(value) > limit:
        raise InputError(f"{key} {value} is outside ±{limit}")
    return value


def _people(row):
    value = _number(row, "people")
    if value < 0:
        raise InputError("people cannot be negative")
    return value


def _yes_no(row):
    value = row["open"].lower()
    if value not in ("yes", "no"):
        raise InputError(f"open must be yes or no, not {row['open']!r}")
    return value == "yes"
