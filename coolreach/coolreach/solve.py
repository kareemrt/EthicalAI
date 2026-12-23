"""Choose which sites to open, and prove how good the choice is.

Two goals are offered:

  most   score = people reached
  fair   score = sum over groups of sqrt(group size x people reached in the group)

The square root makes each extra person count for more in a group that has little
cover. Both scores are "submodular" (a new site never helps more later than it
does now), so greedy choice is sound and an upper limit on any plan is cheap to
compute.
"""

import math
from dataclasses import dataclass

GOALS = ("most", "fair")
EPS = 1e-9


@dataclass(frozen=True)
class Plan:
    chosen: list  # site indexes, most useful first
    before: frozenset  # area indexes reached by the sites already open
    after: frozenset  # area indexes reached once the chosen sites open too
    steps: list  # people newly reached by each chosen site, in order
    certainty: float  # added score is at least this share of the best possible


class _Scorer:
    def __init__(self, areas, goal):
        self.people = [a.people for a in areas]
        self.group = [a.group for a in areas]
        self.fair = goal == "fair"
        self.size = _by_group(self.people, self.group, range(len(areas)))

    def score(self, covered):
        if not self.fair:
            return sum(self.people[i] for i in covered)
        reached = _by_group(self.people, self.group, covered)
        return sum(math.sqrt(self.size[g] * n) for g, n in reached.items())

    def gains(self, covered, reach, options):
        """Score each option would add on top of `covered`."""
        reached = _by_group(self.people, self.group, covered) if self.fair else {}
        return {s: self._gain(reach[s] - covered, reached) for s in options}

    def _gain(self, new, reached):
        if not self.fair:
            return sum(self.people[i] for i in new)
        return sum(
            math.sqrt(self.size[g]) * (math.sqrt(reached.get(g, 0) + n) - math.sqrt(reached.get(g, 0)))
            for g, n in _by_group(self.people, self.group, new).items()
        )


def solve(areas, sites, reach, k, goal="most"):
    """Pick up to `k` candidate sites to add to those already open."""
    if goal not in GOALS:
        raise ValueError(f"goal must be one of {GOALS}")
    if k < 0:
        raise ValueError("k cannot be negative")
    scorer = _Scorer(areas, goal)
    before = _union(reach, (s for s, site in enumerate(sites) if site.open))
    options = [s for s, site in enumerate(sites) if not site.open]

    chosen, limit = _greedy(scorer, reach, before, options, k)
    chosen = _swap(scorer, reach, before, options, chosen)
    # Re-order the final set so the first site listed is the most useful one to open first.
    chosen, _ = _greedy(scorer, reach, before, chosen, len(chosen))

    after, steps = before, []
    for s in chosen:
        steps.append(sum(areas[i].people for i in reach[s] - after))
        after |= reach[s]

    base = scorer.score(before)
    limit = min(limit, _limit(scorer, reach, after, options, k))
    room = limit - base
    certainty = min(1.0, (scorer.score(after) - base) / room) if room > EPS else 1.0
    return Plan(chosen, before, after, steps, certainty)


def _greedy(scorer, reach, covered, options, k):
    """Repeatedly take the best next site. Also returns an upper limit on any k-site plan."""
    chosen, limit = [], _limit(scorer, reach, covered, options, k)
    while len(chosen) < k:
        gains = scorer.gains(covered, reach, [s for s in options if s not in chosen])
        best = max(gains, key=gains.get, default=None)
        if best is None or gains[best] <= EPS:
            break
        chosen.append(best)
        covered |= reach[best]
        limit = min(limit, _limit(scorer, reach, covered, options, k))
    return chosen, limit


def _swap(scorer, reach, before, options, chosen):
    """Trade one chosen site for another while that helps: this fixes greedy's early mistakes."""
    chosen, improved = list(chosen), True
    while improved:
        improved = False
        for slot, old in enumerate(chosen):
            rest = before | _union(reach, (s for s in chosen if s != old))
            gains = scorer.gains(rest, reach, [s for s in options if s not in chosen or s == old])
            best = max(gains, key=gains.get)
            if gains[best] > gains[old] + EPS * max(1.0, gains[old]):
                chosen[slot] = best
                improved = True
    return chosen


def _limit(scorer, reach, covered, options, k):
    """No k-site plan can beat what is covered now plus the k largest gains still on offer."""
    gains = scorer.gains(covered, reach, options).values()
    return scorer.score(covered) + sum(sorted(gains, reverse=True)[:k])


def _union(reach, picks):
    return frozenset().union(*(reach[s] for s in picks))


def _by_group(people, group, indexes):
    totals = {}
    for i in indexes:
        totals[group[i]] = totals.get(group[i], 0) + people[i]
    return totals
