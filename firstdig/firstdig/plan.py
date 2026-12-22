"""Turn estimates into a dig list, keeping part of the budget honest."""

import random
from collections import Counter, defaultdict
from dataclasses import dataclass

from .model import Model


@dataclass
class Dig:
    line: object
    chance: float
    why: str
    nearby: int  # verified digs in the same 500 m map square


def plan(lines, digs, check_share=0.1, seed=0):
    """Return (dig list, all unknown lines scored).

    A random `check_share` of digs is drawn from every unknown line first. Chasing only
    high scores would mean never learning where the model is wrong.
    """
    if digs < 1 or not 0 <= check_share <= 1:
        raise ValueError("digs must be at least 1 and the check share between 0 and 1")
    verified = [l for l in lines if l.found is not None]
    model = Model(verified)
    evidence = Counter(_neighbourhood(l) for l in verified)

    scored = []
    for line in lines:
        if line.found is None:
            why = "; ".join(model.reasons(line)) or "no strong clue"
            here = _neighbourhood(line)
            scored.append(Dig(line, model.chance(line), why, evidence[here] if here else 0))
    scored.sort(key=lambda d: (-d.chance, d.line.id))

    digs = min(digs, len(scored))
    checks = random.Random(seed).sample(scored, round(digs * check_share))
    chosen = {d.line.id for d in checks}
    ranked = [d for d in scored if d.line.id not in chosen][: digs - len(checks)]
    for dig in checks:
        dig.why = "random check"
    return _spread(ranked, checks), scored


def _spread(ranked, checks):
    """Space the random checks evenly, so they survive if the budget runs out early."""
    total = len(ranked) + len(checks)
    slots = {(2 * i + 1) * total // (2 * len(checks)) for i in range(len(checks))}
    ranked, checks = iter(ranked), iter(checks)
    return [next(checks) if at in slots else next(ranked) for at in range(total)]


def by_group(chosen, scored, column):
    """Per group: unknown lines, share of expected bad pipes, share of digs, lines with no evidence."""
    table = defaultdict(lambda: [0, 0.0, 0, 0])
    for dig in scored:
        row = table[_label(dig, column)]
        row[0] += 1
        row[1] += dig.chance
        row[3] += dig.nearby == 0
    for dig in chosen:
        table[_label(dig, column)][2] += 1
    expected = sum(d.chance for d in scored) or 1
    return [(name, n, e / expected, d / (len(chosen) or 1), blind)
            for name, (n, e, d, blind) in sorted(table.items())]


def _label(dig, column):
    return (dig.line.row.get(column) or "").strip() or "not recorded"


def _neighbourhood(line):
    return next((c for c in line.clues if c.startswith("@500:")), None)
