"""How smoky a room gets: a one-equation, steady-state, well-mixed room.

Smoke leaks in with outdoor air. It leaves by settling on surfaces, by being
carried back out, and through any air cleaner that is running:

                        penetration x air changes
    indoor/outdoor = --------------------------------
                     air changes + settling + CADR/volume

Every rate is "per hour". CADR is clean air delivery rate, in m3 per hour.
"""

import csv
from dataclasses import dataclass

# Typical rooms, used when a room has not been measured: (air changes per hour,
# settling per hour, penetration). The first two are means across 50 day-care
# classrooms (doi 10.1111/ina.12679). Penetration is backed out of the same
# study's indoor/outdoor ratios, 0.65 and 0.47, and capped at 1.
AIR = {
    "windows": (1.47, 0.67, 0.95),
    "aircon": (0.86, 1.03, 1.00),
}


@dataclass(frozen=True)
class Room:
    name: str
    people: float
    hours: float      # hours a day those people spend in it
    volume: float     # m3
    leak: float       # penetration x air changes, per hour
    loss: float       # everything that removes smoke today, per hour
    weight: float = 1  # how much one person-hour here counts

    def ratio(self, cadr=0):
        """Indoor smoke as a share of outdoor smoke, with `cadr` m3/h added."""
        return self.leak / (self.loss + cadr / self.volume)

    def dose(self, cadr=0):
        """Smoke breathed here per day, in weighted 'person-hours outdoors'."""
        return self.people * self.hours * self.weight * self.ratio(cadr)


@dataclass(frozen=True)
class Kit:
    name: str
    cadr: float  # m3/h
    cost: int


def make_room(name, people, hours, area, height=2.7, air="windows",
              weight=1, ach=None, ratio=None, existing_cadr=0):
    """Build a Room from things you can count, pace out or measure."""
    if air not in AIR:
        raise ValueError(f"air must be one of {', '.join(AIR)}, not {air!r}")
    if min(people, hours, weight, existing_cadr) < 0 or min(area, height) <= 0:
        raise ValueError("sizes must be above zero and counts cannot be negative")
    if hours > 24:
        raise ValueError("hours is per day, so it cannot be more than 24")
    typical_ach, settling, penetration = AIR[air]
    ach = typical_ach if ach is None else ach
    if ach <= 0:
        raise ValueError("ach must be above zero")
    volume = area * height
    leak = penetration * ach
    loss = ach + settling + existing_cadr / volume
    if ratio is not None:  # a sensor reading beats any assumption about losses
        if not 0 < ratio <= 1:
            raise ValueError("ratio is indoor / outdoor, so between 0 and 1")
        loss = leak / ratio
    return Room(name, people, hours, volume, leak, loss, weight)


def _rows(path, required):
    """Yield (line number, row) with blank cells dropped."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in required if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"{path}: missing column {', '.join(missing)}")
        for row in reader:
            yield reader.line_num, {
                k: v.strip() for k, v in row.items() if k and v and v.strip()}


def _number(row, column):
    try:
        value = float(row[column])
    except KeyError:
        raise ValueError(f"{column} is empty") from None
    except ValueError:
        raise ValueError(f"{column} is not a number: {row[column]!r}") from None
    if not abs(value) < float("inf"):  # also catches nan
        raise ValueError(f"{column} is not a usable number: {row[column]!r}")
    return value


def load_rooms(path):
    columns = {"height_m": "height", "weight": "weight", "ach": "ach",
               "ratio": "ratio", "existing_cadr": "existing_cadr"}
    rooms = []
    for line, row in _rows(path, ("room", "people", "hours", "area_m2")):
        try:
            extra = {arg: _number(row, c) for c, arg in columns.items() if c in row}
            if "air" in row:
                extra["air"] = row["air"].lower()
            rooms.append(make_room(
                row.get("room", f"Room {line}"), _number(row, "people"),
                _number(row, "hours"), _number(row, "area_m2"), **extra))
        except ValueError as e:
            raise ValueError(f"{path} line {line}: {e}") from None
    if not any(r.dose() for r in rooms):
        raise ValueError(f"{path}: no occupied rooms")
    return rooms


def load_kits(path, real_world=1.0):
    """Read air cleaners, scaling each rating to what it delivers in use."""
    kits = []
    for line, row in _rows(path, ("kit", "cadr_m3h", "cost")):
        try:
            cadr, cost = _number(row, "cadr_m3h"), _number(row, "cost")
            if cadr <= 0 or cost < 1 or cost != int(cost):
                raise ValueError("cadr_m3h must be above 0 and cost a whole number")
            kits.append(Kit(row.get("kit", f"Kit {line}"), cadr * real_world, int(cost)))
        except ValueError as e:
            raise ValueError(f"{path} line {line}: {e}") from None
    if not kits:
        raise ValueError(f"{path}: no air cleaners listed")
    return kits
