"""Read the CSV files and turn them into a Town: who, what, where, and how long between."""

import csv
import math
from dataclasses import dataclass
from pathlib import Path

DEFAULT_LOAD_MIN = 5
UNLOAD_MIN = 5
CLOSED = math.inf


class InputError(Exception):
    """Something in the input files needs fixing. The message says where."""


@dataclass(frozen=True)
class Home:
    name: str
    place: int
    seats: int        # people who can sit in an ordinary car seat
    wheelchairs: int  # people who must stay in their wheelchair
    load: float       # minutes from pulling up to pulling away
    first: bool       # must be planned before anyone else
    note: str = ""
    address: str = ""

    @property
    def people(self):
        return self.seats + self.wheelchairs


@dataclass(frozen=True)
class Vehicle:
    name: str
    place: int
    seats: int
    wheelchairs: int
    ready: float  # minutes after "now"
    note: str = ""


@dataclass(frozen=True)
class Shelter:
    name: str
    place: int
    room: int
    step_free: bool


@dataclass(frozen=True)
class Town:
    homes: tuple
    vehicles: tuple
    shelters: tuple
    points: tuple    # (lat, lon) for each place
    travel: tuple    # travel[a][b] = minutes
    deadline: float  # minutes after "now"
    now: int         # minutes after midnight, for printing clock times


# --- clock times -----------------------------------------------------------

def parse_clock(text):
    try:
        hours, minutes = (int(part) for part in text.strip().split(":"))
    except ValueError:
        raise InputError(f"'{text}' is not a time. Use 24-hour HH:MM, like 16:30.") from None
    if not (0 <= hours < 24 and 0 <= minutes < 60):
        raise InputError(f"'{text}' is not a time. Use 24-hour HH:MM, like 16:30.")
    return hours * 60 + minutes


def clock(now, minutes):
    """Clock time `minutes` after `now`, rounded to the nearest minute."""
    total = (now + math.floor(minutes + 0.5)) % 1440
    return f"{total // 60:02d}:{total % 60:02d}"


def minutes_until(now, then):
    """Minutes from now to a ready time. Up to 12 hours back means 'already ready'."""
    ahead = (then - now) % 1440
    return 0 if ahead > 720 else ahead


# --- reading files ---------------------------------------------------------

class Row:
    """One CSV row that can explain what is wrong with it."""

    def __init__(self, file, line, cells):
        self.where = f"{file} line {line}"
        self.cells = cells

    def text(self, column, default=None):
        value = (self.cells.get(column) or "").strip()
        if value:
            return value
        if default is None:
            raise InputError(f"{self.where}: '{column}' is empty.")
        return default

    def number(self, column, default=None, low=0.0, high=math.inf, whole=False):
        text = self.text(column, None if default is None else str(default))
        try:
            value = int(text) if whole else float(text)
        except ValueError:
            kind = "a whole number" if whole else "a number"
            raise InputError(f"{self.where}: {column} '{text}' is not {kind}.") from None
        if not low <= value <= high:  # also rejects nan
            raise InputError(f"{self.where}: {column} {text} is out of range.")
        return value

    def yes(self, column, default="no"):
        text = self.text(column, default).lower()
        if text not in ("yes", "no"):
            raise InputError(f"{self.where}: {column} must be yes or no, not '{text}'.")
        return text == "yes"

    def point(self):
        return self.number("lat", low=-90, high=90), self.number("lon", low=-180, high=180)


def read_rows(path, required):
    try:
        with open(path, newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            reader.fieldnames = [(name or "").strip().lower() for name in reader.fieldnames or []]
            missing = [name for name in required if name not in reader.fieldnames]
            if missing:
                raise InputError(f"{path.name}: missing column {', '.join(missing)}.")
            return [Row(path.name, reader.line_num, cells) for cells in reader
                    if any(isinstance(v, str) and v.strip() for v in cells.values())]
    except FileNotFoundError:
        raise InputError(f"{path} not found.") from None
    except (UnicodeDecodeError, csv.Error):
        raise InputError(f"{path.name} is not a readable CSV file. Save it as CSV UTF-8.") from None


# --- travel times ----------------------------------------------------------

def straight_line_km(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 6371 * math.asin(math.sqrt(h))


def travel_table(points, kmh, detour):
    """Estimated minutes between every pair of places."""
    return [[straight_line_km(a, b) * detour / kmh * 60 for b in points] for a in points]


def apply_known_times(table, path, index):
    """Replace estimates with known minutes, or 'closed'. Rows apply both ways
    unless the opposite direction has its own row."""
    known = {}
    for row in read_rows(path, ("from", "to", "minutes")):
        ends = []
        for column in ("from", "to"):
            name = row.text(column)
            if name not in index:
                raise InputError(f"{row.where}: no home, vehicle or shelter is called '{name}'.")
            ends.append(index[name])
        closed = row.text("minutes").lower() == "closed"
        known[tuple(ends)] = CLOSED if closed else row.number("minutes")
    for (a, b), minutes in known.items():
        table[a][b] = minutes
        if (b, a) not in known:
            table[b][a] = minutes


# --- putting it together ---------------------------------------------------

def load_town(folder, now, deadline, kmh=25, detour=1.4):
    """Read homes.csv, vehicles.csv, shelters.csv and, if present, travel.csv."""
    folder = Path(folder)
    minutes = (deadline - now) % 1440
    if minutes == 0:
        raise InputError("The deadline is the same as the start time.")

    points, index = [], {}

    def add_place(row):
        name = row.text("name")
        if name in index:
            raise InputError(f"{row.where}: the name '{name}' is used twice. Names must be unique.")
        index[name] = len(points)
        points.append(row.point())
        return name, index[name]

    homes = []
    for row in read_rows(folder / "homes.csv", ("name", "lat", "lon", "seats", "wheelchairs")):
        home = Home(*add_place(row), row.number("seats", 0, whole=True),
                    row.number("wheelchairs", 0, whole=True),
                    row.number("load_min", DEFAULT_LOAD_MIN),
                    row.yes("first"), row.text("note", ""), row.text("address", ""))
        if not home.people:
            raise InputError(f"{row.where}: {home.name} has nobody to collect.")
        homes.append(home)

    vehicles = []
    for row in read_rows(folder / "vehicles.csv", ("name", "lat", "lon", "seats", "wheelchairs")):
        ready = row.text("ready", "")
        vehicles.append(Vehicle(*add_place(row), row.number("seats", 0, whole=True),
                                row.number("wheelchairs", 0, whole=True),
                                minutes_until(now, parse_clock(ready)) if ready else 0,
                                row.text("note", "")))

    shelters = [Shelter(*add_place(row), row.number("room", whole=True), row.yes("step_free"))
                for row in read_rows(folder / "shelters.csv",
                                     ("name", "lat", "lon", "room", "step_free"))]

    for found, file in ((homes, "homes.csv"), (vehicles, "vehicles.csv"),
                        (shelters, "shelters.csv")):
        if not found:
            raise InputError(f"{file} has no rows.")

    table = travel_table(points, kmh, detour)
    if (folder / "travel.csv").exists():
        apply_known_times(table, folder / "travel.csv", index)

    return Town(tuple(homes), tuple(vehicles), tuple(shelters), tuple(points),
                tuple(map(tuple, table)), minutes, now)
