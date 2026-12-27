"""Check the scan against a slow, independent search on random towns."""

import random
import unittest

from lastbus.compare import BACK, OUT, Home, Place, _stuck, compare, restore
from lastbus.gtfs import Call, Feed, Trip
from lastbus.router import Near, Network

SLACK, HORIZON = 120, 5400


def town(rng, trips=14):
    stops = [(round(44 + rng.random() * .03, 5), round(-63 + rng.random() * .03, 5))
             for _ in range(9)]
    made = []
    for n in range(trips):
        t, calls = rng.randrange(0, 9000, 60), []
        for stop in rng.sample(stops, rng.randint(2, 5)):
            leave = t + rng.choice((0, 0, 60))
            calls.append(Call(stop, t, leave, rng.random() > .1, rng.random() > .1))
            t = leave + rng.randrange(0, 900, 60)
        made.append(Trip(str(n), "", tuple(calls)))
    return stops, made


def earliest(trips, near, start, goal, t0):
    """Earliest arrival by trying every trip from every reached stop until nothing improves."""
    direct = near.walk(start, goal)
    best = t0 + direct if direct is not None else float("inf")
    at = {s: t0 + w for s, w in near(start)}  # when you can first stand at each stop
    improved = True
    while improved:
        improved = False
        for trip in trips:
            for i, on in enumerate(trip.calls):
                if not on.board or at.get(on.stop, float("inf")) + SLACK > on.dep:
                    continue
                for off in trip.calls[i + 1:]:
                    if not off.alight:
                        continue
                    end = near.walk(off.stop, goal)
                    if end is not None:
                        best = min(best, off.arr + end)
                    for s, w in near(off.stop):
                        if off.arr + w < at.get(s, float("inf")):
                            at[s], improved = off.arr + w, True
    return best


def latest(trips, near, start, goal, deadline):
    """Latest departure: only moments that just catch some vehicle can be optimal."""
    direct = near.walk(start, goal)
    options = [deadline - direct] if direct is not None else []
    options += [c.dep - SLACK - w for t in trips for c in t.calls
                for s, w in near(start) if s == c.stop]
    # A hair early, so floating point cannot miss a bus caught exactly on time.
    return max((t for t in options
                if earliest(trips, near, start, goal, t - 1e-6) <= deadline + 1e-5),
               default=float("-inf"))


class Oracle(unittest.TestCase):
    def test_scan_matches_exhaustive_search(self):
        reached = missed = 0
        for seed in range(120):
            rng = random.Random(seed)
            stops, trips = town(rng)
            near = Near(stops)
            net = Network(trips, near, HORIZON, SLACK)
            place = Place("p", rng.choice(stops), 7200, 3600)
            homes = [Home(str(i), (s[0] + .001, s[1])) for i, s in enumerate(stops)]
            out = net.minutes(homes, place, OUT, net.scan(place, OUT)[1])
            back = net.minutes(homes, place, BACK, net.scan(place, BACK)[1])
            for h, o, b in zip(homes, out, back):
                want_o = 7200 - latest(trips, near, h.point, place.point, 7200)
                want_b = earliest(trips, near, place.point, h.point, 3600) - 3600
                for got, want in ((o, want_o), (b, want_b)):
                    if want > HORIZON:
                        self.assertIsNone(got, (seed, h))
                        missed += 1
                    else:
                        self.assertAlmostEqual(got, want / 60, delta=.051, msg=(seed, h))
                        reached += 1
        self.assertGreater(min(reached, missed), 200)  # the test saw plenty of both

    def test_restore_picks_the_best_trip_each_time(self):
        checked = 0
        for seed in range(80):
            rng = random.Random(1000 + seed)
            stops, trips = town(rng, 24)
            near = Near(stops)

            def net(ts):
                return Network(ts, near, HORIZON, SLACK)
            before, after = net(trips), net(trips[:10])
            place = Place("p", stops[0], 7200, 3600)
            homes = [Home(str(i), s, rng.randint(1, 9)) for i, s in enumerate(stops)]
            rows = compare(before, after, homes, [place])
            lost = [r for r in rows if r.status == "lost"]

            def score(trip):  # no shortcuts: score every withdrawn trip in full
                total = 0
                for way, field in ((OUT, "out_after"), (BACK, "back_after")):
                    hit = [r.home for r in lost if getattr(r, field) is None]
                    full = net(trips[:10] + [trip])
                    stuck = _stuck(full, (place, way), hit, full.scan(place, way))
                    total += sum(h.people for h in hit if h not in stuck)
                return total
            best = max(map(score, trips[10:]))
            fixes = restore(rows, before, after, net, 1)
            self.assertEqual(fixes[0].legs if fixes else 0, best, seed)
            checked += best > 0
        self.assertGreater(checked, 20)

    def test_an_unchanged_timetable_loses_nobody(self):
        stops, trips = town(random.Random(3), 24)
        near = Near(stops)
        net = Network(trips, near, HORIZON)
        rows = compare(net, net, [Home("h", s) for s in stops], [Place("p", stops[0], 7200, 3600)])
        self.assertFalse([r for r in rows if r.status in ("lost", "gained", "slower")])


class Walking(unittest.TestCase):
    def test_grid_finds_every_stop_in_reach_at_any_latitude(self):
        for lat in (0, 44, -60, 69):
            rng = random.Random(lat)
            stops = [(lat + rng.random() * .03, 10 + rng.random() * .06) for _ in range(150)]
            near = Near(stops)
            for s in stops[:40]:
                want = {t for t in stops if near.walk(s, t) is not None}
                self.assertEqual({t for t, _ in near(s)}, want)


if __name__ == "__main__":
    unittest.main()
