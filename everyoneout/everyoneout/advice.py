"""Everything a coordinator asks after "what's the plan?"

- timetable: when does each car get where? Recomputed apart from the planner.
- check:     does the plan really obey every rule?
- slack:     how much slower can the roads get before it fails?
- why_left:  why can't this home be reached?
- smallest_ask: what is the least extra help that gets everyone out, and by when?
"""

import math
from dataclasses import dataclass, replace
from itertools import combinations_with_replacement

from .planner import make_plan
from .town import UNLOAD_MIN, Vehicle


@dataclass(frozen=True)
class Stop:
    kind: str       # "home" or "shelter"
    index: int
    arrive: float
    leave: float
    trip: int


def timetable(town, vehicle, route):
    """Stops for one vehicle, in minutes after "now"."""
    van = town.vehicles[vehicle]
    stops, time, here = [], van.ready, van.place
    for number, (shelter, homes) in enumerate(route, 1):
        for h in homes:
            home = town.homes[h]
            arrive = time + town.travel[here][home.place]
            time, here = arrive + home.load, home.place
            stops.append(Stop("home", h, arrive, time, number))
        place = town.shelters[shelter].place
        arrive = time + town.travel[here][place]
        time, here = arrive + UNLOAD_MIN, place
        stops.append(Stop("shelter", shelter, arrive, time, number))
    return stops


def check(town, plan):
    """Broken rules in plain words. An empty list means the plan holds."""
    problems = []
    seen = list(plan.left) + [h for route in plan.routes for _, stops in route for h in stops]
    if sorted(seen) != list(range(len(town.homes))):
        problems.append("a home is missing or appears twice")
    arrivals = [0] * len(town.shelters)
    for v, route in enumerate(plan.routes):
        van = town.vehicles[v]
        for shelter, stops in route:
            riders = [town.homes[h] for h in stops]
            chairs = sum(r.wheelchairs for r in riders)
            arrivals[shelter] += sum(r.people for r in riders)
            if sum(r.seats for r in riders) > van.seats or chairs > van.wheelchairs:
                problems.append(f"{van.name} is overloaded")
            if chairs and not town.shelters[shelter].step_free:
                problems.append(f"{town.shelters[shelter].name} has steps")
        times = timetable(town, v, route)
        if times and not times[-1].leave <= town.deadline + 1e-6:
            problems.append(f"{van.name} finishes after the deadline")
    for shelter, count in zip(town.shelters, arrivals):
        if count > shelter.room:
            problems.append(f"{shelter.name} is over capacity")
    return problems


def slack(town, plan):
    """(factor, vehicle): driving can take `factor` times as long before the
    tightest vehicle misses the deadline. None if nobody drives."""
    tightest = None
    for v, route in enumerate(plan.routes):
        if not route:
            continue
        end = timetable(town, v, route)[-1].leave
        ready = town.vehicles[v].ready
        standing = sum(UNLOAD_MIN + sum(town.homes[h].load for h in stops) for _, stops in route)
        driving = end - ready - standing
        factor = (town.deadline - ready - standing) / driving if driving > 0 else math.inf
        if tightest is None or factor < tightest[0]:
            tightest = (factor, v)
    return tightest


def why_left(town, index):
    """Why one home is not in the plan. Reasons are tried from the
    most certain to the least: "all busy" means the search found no way."""
    home = town.homes[index]
    fits = [v for v in town.vehicles if v.seats >= home.seats and v.wheelchairs >= home.wheelchairs]
    if not fits:
        need = []
        if home.seats:
            need.append(f"{home.seats} seat{'s' * (home.seats > 1)}")
        if home.wheelchairs:
            need.append(f"{home.wheelchairs} wheelchair space{'s' * (home.wheelchairs > 1)}")
        return f"no vehicle has {' and '.join(need)}"
    shelters = [s for s in town.shelters if s.step_free or not home.wheelchairs]
    if not shelters:
        return "no shelter is step-free"
    shelters = [s for s in shelters if s.room >= home.people]
    if not shelters:
        return "no suitable shelter has room for the household"
    soonest = min(v.ready + town.travel[v.place][home.place] + home.load
                  + town.travel[home.place][s.place] + UNLOAD_MIN for v in fits for s in shelters)
    if math.isinf(soonest):
        return "every direct road is closed"
    if soonest > town.deadline:
        return f"even a direct trip finishes {math.ceil(soonest - town.deadline)} min too late"
    if sum(h.people for h in town.homes) > sum(s.room for s in town.shelters):
        return "the shelters do not have room for everyone"
    return "suitable vehicles are all busy with other homes"


CAR = ("ordinary car (4 seats)", 4, 0)
VAN = ("wheelchair van (3 seats, 2 wheelchair spaces)", 3, 2)


def smallest_ask(town, most=3, rounds=400, step=10):
    """The fewest extra vehicles found that get everyone out, starting from the
    roomiest shelter. Returns every mix of that size that works, as
    [(cars, vans, latest start in minutes)], or [] if `most` are not enough."""
    base = max(town.shelters, key=lambda s: (s.step_free, s.room)).place

    def all_out(mix, start):
        extra = tuple(Vehicle(name, base, seats, chairs, start) for name, seats, chairs in mix)
        trial = replace(town, vehicles=town.vehicles + extra)
        return not make_plan(trial, rounds, stop_when_all_out=True).left

    for size in range(1, most + 1):
        works = []
        for mix in combinations_with_replacement((CAR, VAN), size):
            if all_out(mix, 0):
                latest = 0
                while latest + step < town.deadline and all_out(mix, latest + step):
                    latest += step
                works.append((mix.count(CAR), mix.count(VAN), latest))
        if works:
            return works
    return []
