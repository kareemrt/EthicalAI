"""Decide who rides with whom.

A plan is one route per vehicle. A route is a tuple of trips, and a trip is
(shelter, (home, home, ...)): collect those homes in that order, then drop
everyone at that shelter. Everything is an index into the Town.

The search is "ruin and recreate": build a plan, pull a few homes out, put them
back in the cheapest places, keep the result if it is no worse, repeat.
"""

import random
from dataclasses import dataclass

from .town import UNLOAD_MIN


@dataclass(frozen=True)
class Plan:
    routes: tuple  # one per vehicle
    left: tuple    # homes nobody can reach in time


def route_cost(town, vehicle, route):
    """Total minutes people wait to be safe, or None if the route breaks a rule."""
    van, homes, travel = town.vehicles[vehicle], town.homes, town.travel
    time, here, waiting = van.ready, van.place, 0.0
    for shelter_index, stops in route:
        shelter = town.shelters[shelter_index]
        seats = chairs = 0
        for stop in stops:
            home = homes[stop]
            time += travel[here][home.place] + home.load
            here = home.place
            seats += home.seats
            chairs += home.wheelchairs
        if seats > van.seats or chairs > van.wheelchairs or (chairs and not shelter.step_free):
            return None
        time += travel[here][shelter.place] + UNLOAD_MIN
        here = shelter.place
        if time > town.deadline:
            return None
        waiting += time * (seats + chairs)
    return waiting


def with_home_added(town, route, home, free):
    """Every route you get by adding one home to this one."""
    people = town.homes[home].people
    for t, (shelter, stops) in enumerate(route):
        load = people + sum(town.homes[s].people for s in stops)
        for s in range(len(town.shelters)):
            if free[s] + (load - people if s == shelter else 0) < load:
                continue
            for i in range(len(stops) + 1):
                yield route[:t] + ((s, stops[:i] + (home,) + stops[i:]),) + route[t + 1:]
    for s in range(len(town.shelters)):
        if free[s] >= people:
            for t in range(len(route) + 1):
                yield route[:t] + ((s, (home,)),) + route[t:]


def without_homes(route, gone):
    trips = ((s, tuple(h for h in stops if h not in gone)) for s, stops in route)
    return tuple((s, stops) for s, stops in trips if stops)


def free_room(town, routes):
    free = [shelter.room for shelter in town.shelters]
    for route in routes:
        for shelter, stops in route:
            free[shelter] -= sum(town.homes[h].people for h in stops)
    return free


def insert(town, routes, costs, waiting):
    """Put each waiting home in its cheapest place. Returns those that fit nowhere."""
    left = []
    free = free_room(town, routes)
    for home in waiting:
        best = None
        for v, van in enumerate(town.vehicles):
            if town.homes[home].seats > van.seats or town.homes[home].wheelchairs > van.wheelchairs:
                continue
            for route in with_home_added(town, routes[v], home, free):
                cost = route_cost(town, v, route)
                if cost is not None and (best is None or cost - costs[v] < best[0]):
                    best = (cost - costs[v], v, route, cost)
        if best is None:
            left.append(home)
        else:
            _, v, routes[v], costs[v] = best
            free = free_room(town, routes)
    return left


def score(town, left, costs):
    """Lower is better, compared left to right: "first" people left behind,
    all people left behind, then total waiting time."""
    return (sum(town.homes[h].people for h in left if town.homes[h].first),
            sum(town.homes[h].people for h in left),
            round(sum(costs), 6))


def make_plan(town, rounds=1500, stop_when_all_out=False, seed=1):
    """Search for the best plan. The same input always gives the same plan."""
    rng = random.Random(seed)
    homes = town.homes

    # Hardest to place go first: priority, then wheelchairs, then bigger households.
    order = sorted(range(len(homes)),
                   key=lambda h: (-homes[h].first, -homes[h].wheelchairs, -homes[h].people))
    routes, costs = [()] * len(town.vehicles), [0.0] * len(town.vehicles)
    left = insert(town, routes, costs, order)
    best = current = (score(town, left, costs), routes, costs, left)

    for _ in range(rounds):
        if stop_when_all_out and not best[3]:
            break
        _, routes, costs, left = current
        routes, costs = list(routes), list(costs)
        placed = [h for h in range(len(homes)) if h not in left]
        if not placed:
            break

        # Ruin: pull out one home and a few of its neighbours, or a few at random.
        count = rng.randint(1, min(8, len(placed)))
        if rng.random() < 0.5:
            seed_home = homes[rng.choice(placed)].place
            gone = sorted(placed, key=lambda h: town.travel[seed_home][homes[h].place])[:count]
        else:
            gone = rng.sample(placed, count)
        for v, route in enumerate(routes):
            trimmed = without_homes(route, set(gone))
            if trimmed != route:
                cost = route_cost(town, v, trimmed)
                if cost is None:  # known times can make a "shortcut" slower
                    gone += [h for _, stops in trimmed for h in stops]
                    trimmed, cost = (), 0.0
                routes[v], costs[v] = trimmed, cost

        # Recreate: put them back, trying a different order each time.
        waiting = gone + left
        rng.shuffle(waiting)
        if rng.random() < 0.5:
            waiting.sort(key=lambda h: (-homes[h].first, -homes[h].wheelchairs))
        left = insert(town, routes, costs, waiting)

        trial = (score(town, left, costs), routes, costs, left)
        if trial[0][:2] < current[0][:2] or (
                trial[0][:2] == current[0][:2] and trial[0][2] <= current[0][2] * 1.02):
            current = trial
            if trial[0] < best[0]:
                best = trial

    return Plan(tuple(best[1]), tuple(sorted(best[3])))
