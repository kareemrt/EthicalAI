"""Share a budget between rooms. Exact, not a heuristic.

Each room picks one "option": a small set of air cleaners, or nothing. Choosing
one option per room within a budget is a multiple-choice knapsack, solved here
by dynamic programming over the budget. One pass answers every smaller budget
too, which is where the "what would more money buy?" curve comes from.
"""

from dataclasses import dataclass
from itertools import combinations_with_replacement
from math import gcd, inf


@dataclass(frozen=True)
class Option:
    cost: int
    cadr: float
    kits: tuple  # names of the air cleaners


NOTHING = Option(0, 0, ())


@dataclass(frozen=True)
class Plan:
    picks: list   # one Option per room, in room order
    curve: list   # (budget, lowest total dose) for every budget up to yours

    @property
    def cost(self):
        return sum(o.cost for o in self.picks)


def options(kits, max_per_room):
    """Every worthwhile set of cleaners: more money must mean more clean air."""
    sets = [NOTHING]
    for n in range(1, max_per_room + 1):
        for combo in combinations_with_replacement(kits, n):
            sets.append(Option(sum(k.cost for k in combo),
                               sum(k.cadr for k in combo),
                               tuple(k.name for k in combo)))
    sets.sort(key=lambda o: (o.cost, -o.cadr, len(o.kits)))
    best, kept = -1, []
    for o in sets:
        if o.cadr > best:
            best = o.cadr
            kept.append(o)
    return kept


def least_total(rooms, choices, budget, cap=inf):
    """Lowest total dose, with no occupied room above `cap` indoor/outdoor."""
    step = gcd(*(o.cost for o in choices)) or 1
    slots = budget // step
    best = [0.0] * (slots + 1)  # best[b]: lowest dose spending at most b steps
    trail = []
    for room in rooms:
        allowed = [(o.cost // step, room.dose(o.cadr), i)
                   for i, o in enumerate(choices)
                   if not room.dose() or room.ratio(o.cadr) <= cap]
        new, pick = [inf] * (slots + 1), [0] * (slots + 1)
        for cost, dose, i in allowed:
            for b in range(cost, slots + 1):
                total = best[b - cost] + dose
                if total < new[b] - 1e-12:
                    new[b], pick[b] = total, i
        best = new
        trail.append(pick)
    if best[-1] == inf:
        return None

    picks, b = [], slots
    for pick in reversed(trail):
        chosen = choices[pick[b]]
        picks.append(chosen)
        b -= chosen.cost // step
    curve = [(b * step, d) for b, d in enumerate(best) if d < inf]
    return Plan(picks[::-1], curve)


def least_worst(rooms, choices, budget):
    """Make the smokiest occupied room as clean as the budget allows, then
    spend what is left on the lowest total."""
    used = [r for r in rooms if r.dose()]

    def affordable(cap):
        total = 0
        for r in used:
            total += min((o.cost for o in choices if r.ratio(o.cadr) <= cap),
                         default=inf)
        return total <= budget

    levels = sorted({r.ratio(o.cadr) for r in used for o in choices})
    low, high = 0, len(levels) - 1  # the highest level is always affordable
    while low < high:
        mid = (low + high) // 2
        if affordable(levels[mid]):
            high = mid
        else:
            low = mid + 1
    return least_total(rooms, choices, budget, levels[low])


GOALS = {"total": least_total, "worst": least_worst}


def busiest_first(rooms, kits, budget, max_per_room):
    """The common-sense plan to compare with: buy one kind of cleaner, give one
    to each room starting with the busiest, and go round again. Tries every kind
    and returns the best result, so the comparison is a fair one."""
    # Busiest means most (weighted) person-hours a day.
    order = sorted((i for i, r in enumerate(rooms) if r.dose()),
                   key=lambda i: -rooms[i].weight * rooms[i].people * rooms[i].hours)

    def share_out(kit):
        count = [0] * len(rooms)
        for n in range(min(budget // kit.cost, max_per_room * len(order))):
            count[order[n % len(order)]] += 1
        return [Option(n * kit.cost, n * kit.cadr, (kit.name,) * n) for n in count]

    return min(map(share_out, kits), key=lambda picks: total_dose(rooms, picks))


def total_dose(rooms, picks):
    return sum(r.dose(o.cadr) for r, o in zip(rooms, picks))
