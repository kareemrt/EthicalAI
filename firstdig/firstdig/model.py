"""Ridge logistic regression over yes/no clues. Small enough to read, fast enough for a city.

Each clue ("built 1940-1944", "ward 2", a map square) gets one weight. Clues seen in
only a few digs are pulled towards zero, so a lucky street cannot shout.
"""

import math
from collections import defaultdict


class Model:
    def __init__(self, lines, ridge=2.0, max_passes=25, tolerance=0.01):
        y = [line.found for line in lines]
        if None in y or len(set(y)) < 2:
            raise ValueError("training needs verified lines of both kinds: lead/galvanized and non-lead")

        members = defaultdict(list)  # clue -> positions of the lines that have it
        for i, line in enumerate(lines):
            for clue in line.clues:
                members[clue].append(i)

        self.base = math.log(sum(y) / (len(y) - sum(y)))
        self.weights = dict.fromkeys(members, 0.0)
        scores = [self.base] * len(y)

        def step(positions, weight, penalty):
            """One Newton step for a single weight, holding the others still."""
            gradient, curvature = -penalty * weight, penalty
            for i in positions:
                p = _sigmoid(scores[i])
                gradient += y[i] - p
                curvature += p * (1 - p)
            change = gradient / curvature
            for i in positions:
                scores[i] += change
            return change

        for _ in range(max_passes):
            change = step(range(len(y)), 0, 0)
            self.base += change
            largest = abs(change)
            for clue, positions in members.items():
                change = step(positions, self.weights[clue], ridge)
                self.weights[clue] += change
                largest = max(largest, abs(change))
            if largest < tolerance:
                break

    def chance(self, line):
        """Estimated probability that this line needs replacing."""
        return _sigmoid(self.base + sum(self.weights.get(c, 0) for c in line.clues))

    def reasons(self, line, top=2):
        """The clues that raised this line's estimate most, in plain words."""
        push = defaultdict(float)
        for clue in line.clues:
            push["results of nearby digs" if clue[0] == "@" else clue] += self.weights.get(clue, 0)
        ranked = sorted(push.items(), key=lambda kv: -kv[1])
        return [name for name, weight in ranked[:top] if weight > 0.1]


def _sigmoid(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))
