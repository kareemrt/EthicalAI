"""Compare a model's scores on clean vs. leaked items.

If a model does much better on items that appear in its training data than
on items that don't, its headline score is measuring memory, not ability.
"""

import csv
import json
import math
from dataclasses import dataclass

from .scan import Report


def load_scores(path: str, id_field="id", score_field="correct") -> dict[str, float]:
    """Read per-item scores from .jsonl or .csv. Scores may be booleans,
    0/1, or any number in [0, 1]."""
    with open(path, encoding="utf-8") as f:
        rows = csv.DictReader(f) if path.endswith(".csv") else (json.loads(l) for l in f if l.strip())
        return {str(r[id_field]): _num(r[score_field]) for r in rows}


def _num(v) -> float:
    if isinstance(v, str):
        v = v.strip().lower()
        return 1.0 if v in ("true", "yes", "1", "correct") else 0.0 if v in ("false", "no", "0", "") else float(v)
    return float(v)


@dataclass
class Group:
    name: str
    n: int
    mean: float
    ci: float            # 95% normal-approximation half-width


@dataclass
class Inflation:
    groups: list[Group]
    gap: float | None    # contaminated mean minus clean mean, in points
    missing: int         # benchmark items with no score


def _group(name, xs) -> Group:
    if not xs:
        return Group(name, 0, float("nan"), float("nan"))
    m = sum(xs) / len(xs)
    var = sum((x - m) ** 2 for x in xs) / (len(xs) - 1) if len(xs) > 1 else 0.0
    return Group(name, len(xs), m, 1.96 * math.sqrt(var / len(xs)))


def compare(report: Report, scores: dict[str, float]) -> Inflation:
    by = {"all": [], "clean": [], "partial": [], "contaminated": []}
    missing = 0
    for f in report.findings:
        if f.id not in scores:
            missing += 1
            continue
        by["all"].append(scores[f.id])
        if f.verdict in by:
            by[f.verdict].append(scores[f.id])
    groups = [_group(k, v) for k, v in by.items()]
    clean, dirty = groups[1], groups[3]
    gap = (dirty.mean - clean.mean) * 100 if clean.n and dirty.n else None
    return Inflation(groups, gap, missing)
