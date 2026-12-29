"""Compare the planner with sensible dispatch by hand, on random towns.

By hand: whichever car is free first goes to the nearest waiting home it can
carry, fills up with the nearest others that fit, and drives to the nearest
shelter. The van serves wheelchair users first. Run from the project folder: python examples/benchmark.py
"""

import random
import sys
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from everyoneout.advice import check  # noqa: E402
from everyoneout.planner import Plan, make_plan, route_cost  # noqa: E402
from everyoneout.town import Home, Shelter, Town, Vehicle, travel_table  # noqa: E402

TOWNS = 100


def random_town(seed, deadline, homes=20, vehicles=4):
    """Homes across about 6 x 6 km, one in five with a wheelchair user, one van."""
    rng = random.Random(seed)
    points = [(45 + rng.uniform(0, .054), 7 + rng.uniform(0, .076))
              for _ in range(homes + vehicles)] + [(44.99, 7.04)]
    people = []
    for i in range(homes):
        chairs = int(rng.random() < 0.2)
        seats = rng.randint(0, 2) if chairs else rng.randint(1, 4)
        people.append(Home(f"home {i}", i, seats, chairs, rng.randint(4, 12), False))
    cars = [Vehicle("van", homes, 3, 2, 0)]
    cars += [Vehicle(f"car {i}", homes + i, 4, 0, 0) for i in range(1, vehicles)]
    return Town(tuple(people), tuple(cars), (Shelter("school", homes + vehicles, 999, True),),
                tuple(points), tuple(map(tuple, travel_table(points, 25, 1.4))), deadline, 0)


def by_hand(town):
    routes, waiting = [()] * len(town.vehicles), set(range(len(town.homes)))
    free_at = [v.ready for v in town.vehicles]
    active = set(range(len(town.vehicles)))
    while active and waiting:
        v = min(active, key=lambda i: (free_at[i], i))
        van, stops = town.vehicles[v], ()
        here = town.shelters[0].place if routes[v] else van.place
        while True:
            options = [h for h in waiting
                       if route_cost(town, v, routes[v] + ((0, stops + (h,)),)) is not None]
            if not options:
                break
            pick = min(options, key=lambda h: (
                van.wheelchairs > 0 and not town.homes[h].wheelchairs,  # van: wheelchairs first
                town.travel[here][town.homes[h].place], h))
            stops += (pick,)
            waiting.remove(pick)
            here = town.homes[pick].place
        if not stops:
            active.remove(v)
            continue
        routes[v] += ((0, stops),)
        riders = sum(town.homes[h].people for _, s in routes[v] for h in s)
        before = sum(town.homes[h].people for _, s in routes[v][:-1] for h in s)
        spent = route_cost(town, v, routes[v]) - (route_cost(town, v, routes[v][:-1]) or 0)
        free_at[v] = spent / (riders - before)
    return Plan(tuple(routes), tuple(sorted(waiting)))


def one_town(job):
    """(people, wheelchair users, [left, wheelchair users left, all out] per method)"""
    town = random_town(*job)
    results = []
    for plan in (by_hand(town), make_plan(town)):
        assert not check(town, plan)
        left = [town.homes[h] for h in plan.left]
        results.append((sum(h.people for h in left), sum(h.wheelchairs for h in left), not left))
    return sum(h.people for h in town.homes), sum(h.wheelchairs for h in town.homes), results


def main():
    with Pool() as pool:  # one town per processor core
        for deadline in (120, 150, 180):
            rows = pool.map(one_town, [(seed, deadline) for seed in range(TOWNS)])
            print(f"\n{deadline} minutes: {TOWNS} towns, {sum(r[0] for r in rows)} people, "
                  f"{sum(r[1] for r in rows)} wheelchair users")
            print(f"{'':12}{'left behind':>13}{'wheelchair users left':>24}{'towns with all out':>21}")
            for i, name in enumerate(("by hand", "everyoneout")):
                people, chairs, out = (sum(r[2][i][k] for r in rows) for k in range(3))
                print(f"{name:12}{people:>13}{chairs:>24}{out:>21}")


if __name__ == "__main__":
    main()
