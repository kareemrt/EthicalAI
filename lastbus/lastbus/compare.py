"""Compare two timetables: who loses the round trip, and which trips would fix it."""

from typing import NamedTuple

OUT, BACK = False, True
STATUSES = ("lost", "slower", "gained", "kept", "never")


class Place(NamedTuple):
    """Somewhere people must be, with the hours they must be there."""
    name: str
    point: tuple
    arrive_by: int
    leave_after: int


class Home(NamedTuple):
    name: str
    point: tuple
    people: float = 1


class Row(NamedTuple):
    """One home and one place. Each leg is door-to-door minutes, or None."""
    home: Home
    place: Place
    out_before: float
    back_before: float
    out_after: float
    back_after: float
    status: str

    @property
    def reason(self):
        if self.status != "lost":
            return ""
        if self.out_after is None and self.back_after is None:
            return "no way there or back"
        return "no way there in time" if self.out_after is None else "no way home"


class Fix(NamedTuple):
    """A withdrawn trip worth restoring, and the round trips won back so far."""
    trip: object
    legs: float
    reconnected: float


def legs(network, homes, places):
    """{(place index, direction): [minutes per home]}"""
    return {(p, way): list(network.minutes(homes, place, way, network.scan(place, way)[1]))
            for p, place in enumerate(places) for way in (OUT, BACK)}


def status(before, after, slower_by):
    was, now = None not in before, None not in after
    if was and now:
        return "slower" if sum(after) - sum(before) >= slower_by else "kept"
    return "lost" if was else "gained" if now else "never"


def compare(before, after, homes, places, slower_by=20):
    """Return a Row for every home and place."""
    old, new = legs(before, homes, places), legs(after, homes, places)
    rows = []
    for p, place in enumerate(places):
        for home, a, b, c, d in zip(homes, old[p, OUT], old[p, BACK], new[p, OUT], new[p, BACK]):
            rows.append(Row(home, place, a, b, c, d, status((a, b), (c, d), slower_by)))
    return rows


def withdrawn(before, after):
    """Trips in the old timetable with no identical trip in the new one."""
    running = {_signature(t) for t in after.trips}
    return [t for t in before.trips if _signature(t) not in running]


def _signature(trip):
    return tuple((c.stop, c.dep) for c in trip.calls)


def restore(rows, before, after, network_with, limit):
    """Greedily pick up to `limit` withdrawn trips that win back the most lost legs.

    A leg is one direction of one lost round trip, weighted by people. Scoring
    legs rather than round trips lets a pair of trips (one there, one back) be
    found one at a time. Greedy picks are good, not provably optimal.
    """
    lost = [r for r in rows if r.status == "lost"]
    broken = {}
    for r in lost:
        for way, minutes in ((OUT, r.out_after), (BACK, r.back_after)):
            if minutes is None:
                broken.setdefault((r.place, way), []).append(r.home)
    candidates, fixes = withdrawn(before, after), []
    while broken and len(fixes) < limit:
        base = {key: after.scan(*key) for key in broken}
        best, best_score = None, 0
        for trip in candidates:
            score = 0
            for key, homes in broken.items():
                labels = after.scan_with(trip, *key, base[key])
                if labels:
                    score += _people(homes) - _people(_stuck(after, key, homes, labels))
            if score > best_score:
                best, best_score = trip, score
        if best is None:
            break
        candidates.remove(best)
        after = network_with(after.trips + [best])
        for key in list(broken):
            broken[key] = _stuck(after, key, broken[key], after.scan(*key))
            if not broken[key]:
                del broken[key]
        stuck = {(h, place) for (place, _), homes in broken.items() for h in homes}
        reconnected = sum(r.home.people for r in lost if (r.home, r.place) not in stuck)
        fixes.append(Fix(best, best_score, reconnected))
    return fixes


def _people(homes):
    return sum(h.people for h in homes)


def _stuck(network, key, homes, labels):
    """The homes that still cannot complete this leg."""
    minutes = network.minutes(homes, *key, labels[1])
    return [h for h, m in zip(homes, minutes) if m is None]
