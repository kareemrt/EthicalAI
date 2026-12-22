"""Would this have helped? Replay past digs month by month.

For every month, train only on digs from earlier months, rank the lines dug that month,
then compare the top of the list with what was really in the ground.
"""

import random
from collections import defaultdict
from dataclasses import dataclass

from .model import Model

MIN_HISTORY, MIN_MONTH = 200, 20


@dataclass
class Month:
    name: str
    model: list[int]  # outcomes, best-ranked line first
    oldest: list[int]  # the same outcomes, oldest pipe first
    chances: list[tuple[float, int]]


def replay(lines, since=""):
    """One Month for each calendar month that has enough digs and enough history."""
    by_month = defaultdict(list)
    for line in lines:
        if line.found is not None and line.dug:
            by_month[line.dug[:7]].append(line)

    months, history = [], []
    for name in sorted(by_month):
        digs = by_month[name]
        both_kinds = len({l.found for l in history}) == 2
        if name >= since and len(history) >= MIN_HISTORY and len(digs) >= MIN_MONTH and both_kinds:
            model = Model(history)
            scored = [(model.chance(l), l) for l in digs]
            # Ties are broken by id so neither ranking benefits from file order.
            ranked = sorted(scored, key=lambda s: (-s[0], s[1].id))
            by_age = sorted(digs, key=lambda l: (l.year or 9999, l.id))
            months.append(Month(name, [l.found for _, l in ranked], [l.found for l in by_age],
                                [(p, l.found) for p, l in scored]))
        history += digs
    if not months:
        raise ValueError(f"not enough dated digs to replay (need {MIN_HISTORY} earlier digs, "
                         f"then a month with {MIN_MONTH})")
    return months


def hit_rates(months, share=0.25):
    """Hit rate when only the top `share` of each month's list is dug."""
    picks = [max(1, round(len(m.model) * share)) for m in months]
    dug = sum(picks)
    return {
        "model": sum(sum(m.model[:k]) for m, k in zip(months, picks)) / dug,
        "oldest": sum(sum(m.oldest[:k]) for m, k in zip(months, picks)) / dug,
        "average": sum(sum(m.model) for m in months) / sum(len(m.model) for m in months),
    }


def lift_range(months, share=0.25, rounds=2000, seed=0):
    """95% range for model hit rate / average hit rate, resampling whole months."""
    rng, lifts = random.Random(seed), []
    for _ in range(rounds):
        rates = hit_rates(rng.choices(months, k=len(months)), share)
        if rates["average"]:
            lifts.append(rates["model"] / rates["average"])
    lifts.sort()
    return lifts[int(len(lifts) * 0.025)], lifts[int(len(lifts) * 0.975)]


def gains(months, steps=20):
    """Share of bad pipes found after digging 0%, 5%, ... 100% of each month's list."""
    total = sum(sum(m.model) for m in months) or 1

    def curve(order):
        return [sum(sum(getattr(m, order)[: round(len(m.model) * s / steps)]) for m in months) / total
                for s in range(steps + 1)]

    return {"model": curve("model"), "oldest": curve("oldest")}


def calibration(months, edges=(0, 0.05, 0.1, 0.2, 0.3, 0.5, 1.01)):
    """When the model said 20-30%, how often was it right? Rows of (low, high, n, said, was)."""
    pairs = [pair for m in months for pair in m.chances]
    table = []
    for low, high in zip(edges, edges[1:]):
        inside = [(p, y) for p, y in pairs if low <= p < high]
        if inside:
            n = len(inside)
            table.append((low, min(high, 1), n, sum(p for p, _ in inside) / n, sum(y for _, y in inside) / n))
    return table


def missed_below(months, cutoff=0.1):
    """Of all bad pipes found, how many had been scored under `cutoff`? Returns (missed, total)."""
    bad = [p for m in months for p, y in m.chances if y]
    return sum(p < cutoff for p in bad), len(bad)
