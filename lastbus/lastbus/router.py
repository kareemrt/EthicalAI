"""Find how late you can leave, and how early you get home.

One backward Connection Scan answers "what is the latest I can leave each stop
and still arrive by the deadline?" for every stop at once. The trip home is the
same question with time running backwards, so the same scan answers it on a
mirrored timetable.
"""

import math
from bisect import bisect_left
from collections import defaultdict
from itertools import pairwise

NEVER = -math.inf
METRES_PER_DEGREE = 111_195


class Near:
    """Stops within walking distance of a point, with the walk in seconds."""

    def __init__(self, stops, max_minutes=10, speed=1.2, detour=1.3):
        self.pace = detour / speed  # seconds per straight-line metre
        self.reach = max_minutes * 60 / self.pace
        self.cells, self.cache = defaultdict(list), {}
        self.size = self.reach / METRES_PER_DEGREE or 1e-6
        # Longitude degrees shrink towards the poles; widen cells to match.
        widest = max((abs(lat) for lat, _ in stops), default=0) + self.size
        self.wide = self.size / max(math.cos(math.radians(min(widest, 89))), 0.01)
        for stop in stops:
            self.cells[self._cell(stop)].append(stop)

    def _cell(self, point):
        return math.floor(point[0] / self.size), math.floor(point[1] / self.wide)

    def walk(self, a, b):
        """Seconds on foot from a to b, or None if that is too far."""
        north = (b[0] - a[0]) * METRES_PER_DEGREE
        east = (b[1] - a[1]) * METRES_PER_DEGREE * math.cos(math.radians((a[0] + b[0]) / 2))
        metres = math.hypot(north, east)
        return metres * self.pace if metres <= self.reach else None

    def __call__(self, point):
        if point not in self.cache:
            y, x = self._cell(point)
            nearby = (s for i in (-1, 0, 1) for j in (-1, 0, 1)
                      for s in self.cells.get((y + i, x + j), ()))
            self.cache[point] = [(s, w) for s in nearby
                                 if (w := self.walk(point, s)) is not None]
        return self.cache[point]


def links(trip, trip_id, home):
    """A trip as stop-to-stop hops; `home` mirrors time to run it backwards."""
    for i, (a, b) in enumerate(pairwise(trip.calls)):
        if home:
            yield -b.arr, -i, -a.dep, b.stop, a.stop, trip_id, b.alight, a.board
        else:
            yield a.dep, i, b.arr, a.stop, b.stop, trip_id, a.board, b.alight


class Network:
    """A day's trips, ready to answer both directions."""

    def __init__(self, trips, near, horizon, slack=120):
        self.trips, self.near, self.horizon, self.slack = trips, near, horizon, slack
        self.hops = {home: sorted(h for i, t in enumerate(trips) for h in links(t, i, home))
                     for home in (False, True)}

    def scan(self, place, home):
        """Return (arrive, ready) for one place and direction.

        arrive[stop]: latest you may get off there and still make it.
        ready[stop]:  latest you may be standing there and still make it.
        """
        deadline = -place.leave_after if home else place.arrive_by
        # Slack belongs before boarding. In the mirror that is the place's end, not home's.
        lead = self.slack if home else 0
        arrive = {stop: deadline - walk - lead for stop, walk in self.near(place.point)}
        ready = {}
        self._relax(self._window(place, home, deadline), arrive, ready)
        return arrive, ready

    def scan_with(self, trip, place, home, labels):
        """Update a finished scan as if `trip` also ran. None if it helps nobody.

        Only hops before the first improvement can change, so most work is skipped.
        """
        arrive, ready = map(dict, labels)
        earliest = (-place.leave_after if home else place.arrive_by) - self.horizon
        hops = [h for h in links(trip, -1, home) if h[0] >= earliest]
        improved = self._relax(sorted(hops), arrive, ready)
        if improved is None:
            return None
        self._relax(self._window(place, home, improved), arrive, ready)
        return arrive, ready

    def _window(self, place, home, until):
        deadline = -place.leave_after if home else place.arrive_by
        hops = self.hops[home]
        return hops[bisect_left(hops, (deadline - self.horizon,)):bisect_left(hops, (until + 1,))]

    def _relax(self, hops, arrive, ready):
        """Go through hops, latest first, improving labels. Return the latest time improved."""
        aboard, improved = set(), None
        for dep, _, arr, a, b, trip, can_board, can_alight in reversed(hops):
            if trip not in aboard:
                if not can_alight or arr > arrive.get(b, NEVER):
                    continue
                aboard.add(trip)
            if can_board and dep - self.slack > ready.get(a, NEVER):
                ready[a] = t = dep - self.slack
                improved = t if improved is None else max(improved, t)
                for stop, walk in self.near(a):
                    if t - walk > arrive.get(stop, NEVER):
                        arrive[stop] = t - walk
        return improved

    def minutes(self, homes, place, home, ready):
        """Door-to-door minutes for each home, waiting included; None if out of reach."""
        deadline = -place.leave_after if home else place.arrive_by
        lead = self.slack if home else 0
        for h in homes:
            direct = self.near.walk(h.point, place.point)
            best = deadline - direct if direct is not None else NEVER
            for stop, walk in self.near(h.point):
                best = max(best, ready.get(stop, NEVER) + lead - walk)
            took = deadline - best
            yield round(took / 60, 1) if took <= self.horizon else None
