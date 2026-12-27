"""Build the fictional town of Millbrook: two timetables, five places, 36 homes.

Everything here is invented. Run `python examples/make_demo.py` to regenerate.
"""

import csv
import random
import sys
import zipfile
from pathlib import Path

LAT, LON, STEP = 44.00, -90.00, 0.0063  # about 700 m between stops, north to south
CROSS = STEP / 0.72                     # the same distance, east to west

ROUTES = {  # stops as (east, north) grid steps from the centre
    "1": ("Main Street", [(x, 0) for x in range(-6, 7)]),
    "2": ("Hospital", [(0, y) for y in range(0, 7)] + [(1, 6), (2, 6), (3, 6)]),
    "3": ("Riverside", [(0, -y) for y in range(0, 6)] + [(-1, -5), (-2, -5), (-3, -5)]),
}
PLACES = [
    ("Hospital day shift", (3, 6), "07:00", "19:00"),
    ("Dialysis clinic", (2, 6), "06:30", "11:00"),
    ("Supermarket", (6, 0), "10:30", "11:30"),
    ("Evening college", (0, 0), "18:00", "21:00"),
    ("Warehouse night shift", (-6, 0), "22:00", "06:00"),
]


def every(start, end, step):
    return list(range(start * 60, end * 60 + 1, step))


BEFORE = {"1": every(5, 23, 30), "2": every(5, 23, 30), "3": every(5, 23, 30)}
AFTER = {  # the "modest efficiency plan": fewer than a quarter of trips go
    "1": every(5, 22, 30),
    "2": every(6, 21, 30),
    "3": [t for t in every(6, 19, 30) if not 9 * 60 < t < 15 * 60 or t % 60 == 0],
}


def where(cell):
    return round(LAT + cell[1] * STEP, 5), round(LON + cell[0] * CROSS, 5)


def stop_name(cell):
    def side(n, plus, minus):
        return f"{abs(n)}{plus if n > 0 else minus}" if n else "Centre"
    return "Central Station" if cell == (0, 0) else (
        f"{side(cell[0], 'E', 'W')} / {side(cell[1], 'N', 'S')}")


def feed(path, timetable):
    cells = sorted({c for _, stops in ROUTES.values() for c in stops})
    ids = {c: f"S{i:02d}" for i, c in enumerate(cells)}
    trips, times = [], []
    for route, starts in timetable.items():
        name, stops = ROUTES[route]
        for way, (order, sign) in enumerate(((stops, name), (stops[::-1], "Central"))):
            for start in starts:
                trip = f"{route}-{way}-{start}"
                trips.append((route, "daily", trip, sign))
                for i, cell in enumerate(order):
                    t = start + 3 * i
                    clock = f"{t // 60:02d}:{t % 60:02d}:00"
                    times.append((trip, clock, clock, ids[cell], i))
    files = {
        "agency.txt": ("agency_name,agency_url,agency_timezone",

                       [("Millbrook Transit (fictional)", "https://example.org",
                         "America/Chicago")]),
        "calendar.txt": ("service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
                         "start_date,end_date", [("daily", *"1111111", "20260101", "20271231")]),
        "stops.txt": ("stop_id,stop_name,stop_lat,stop_lon",
                      [(ids[c], stop_name(c), *where(c)) for c in cells]),
        "routes.txt": ("route_id,route_short_name,route_long_name,route_type",
                       [(r, r, name, 3) for r, (name, _) in ROUTES.items()]),
        "trips.txt": ("route_id,service_id,trip_id,trip_headsign", trips),
        "stop_times.txt": ("trip_id,arrival_time,departure_time,stop_id,stop_sequence", times),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, (header, rows) in files.items():
            body = "\n".join([header, *(",".join(map(str, r)) for r in rows)]) + "\n"
            z.writestr(zipfile.ZipInfo(name), body, zipfile.ZIP_DEFLATED)  # fixed date: same bytes


def table(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(header.split(","))
        out.writerows(rows)


def build(folder):
    folder = Path(folder)
    feed(folder / "before.zip", BEFORE)
    feed(folder / "after.zip", AFTER)
    table(folder / "places.csv", "name,lat,lon,arrive_by,leave_after",
          [(n, *where(c), a, b) for n, c, a, b in PLACES])
    rng = random.Random(7)
    cells = sorted({c for _, stops in ROUTES.values() for c in stops})
    homes = []
    for i in range(36):
        x, y = rng.choice(cells)
        spot = x + rng.uniform(-.4, .4), y + rng.uniform(-.4, .4)
        homes.append((f"Block {i + 1:02d}", *where(spot), rng.randrange(20, 160, 10)))
    table(folder / "homes.csv", "name,lat,lon,people", homes)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent)
