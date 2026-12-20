"""The audit itself: selection rates, impact ratios and a status per group.

Impact ratio = a group's selection rate / the highest group's selection rate.
Under the US "four-fifths rule" (EEOC Uniform Guidelines, 29 CFR 1607.4(D)),
a ratio below 0.80 is evidence of adverse impact. NYC Local Law 144 requires
these ratios to be published for automated hiring tools.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Optional

from .data import UNKNOWN, Dataset
from .stats import two_proportion_p, wilson

# Status values, most to least serious.
ADVERSE = "adverse"      # ratio below threshold AND unlikely to be chance
WATCH = "watch"          # ratio below threshold but sample too noisy to be sure
OK = "ok"
REFERENCE = "reference"  # the highest-rate group everyone is compared against
EXCLUDED = "excluded"    # too small a share of the data to compare fairly


@dataclass
class GroupStat:
    name: str
    n: int
    selected: int
    share: float
    rate: float
    ci: tuple[float, float]
    impact_ratio: Optional[float] = None
    p_value: Optional[float] = None
    status: str = OK
    tpr: Optional[float] = None   # selected among truly qualified
    fpr: Optional[float] = None   # selected among truly unqualified


@dataclass
class Dimension:
    name: str                      # "sex", or "sex × race" for intersections
    groups: list[GroupStat]
    unknown: int = 0
    reference: Optional[str] = None

    @property
    def worst(self) -> Optional[GroupStat]:
        scored = [g for g in self.groups if g.impact_ratio is not None and g.status != EXCLUDED]
        return min(scored, key=lambda g: g.impact_ratio, default=None)


@dataclass
class Audit:
    dimensions: list[Dimension]
    total: int
    overall_rate: float
    threshold: float
    alpha: float
    min_share: float
    notes: list[str] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(g.status == status for d in self.dimensions for g in d.groups)

    @property
    def verdict(self) -> str:
        if self.count(ADVERSE):
            return ADVERSE
        if self.count(WATCH):
            return WATCH
        return OK


def _rate(num: int, den: int) -> Optional[float]:
    return num / den if den else None


def audit_dimension(name: str, keys: list[str], data: Dataset, threshold: float,
                    alpha: float, min_share: float) -> Dimension:
    buckets: dict[str, list] = defaultdict(list)
    for r in data.records:
        values = [r.groups[k] for k in keys]
        label = UNKNOWN if UNKNOWN in values else " · ".join(values)
        buckets[label].append(r)

    unknown = len(buckets.pop(UNKNOWN, []))
    known = sum(len(v) for v in buckets.values())

    groups = []
    for label, recs in buckets.items():
        n, sel = len(recs), sum(r.selected for r in recs)
        g = GroupStat(label, n, sel, n / known if known else 0, sel / n, wilson(sel, n))
        if data.has_labels:
            pos = [r for r in recs if r.label]
            neg = [r for r in recs if r.label is False]
            g.tpr = _rate(sum(r.selected for r in pos), len(pos))
            g.fpr = _rate(sum(r.selected for r in neg), len(neg))
        if g.share < min_share:
            g.status = EXCLUDED
        groups.append(g)

    eligible = [g for g in groups if g.status != EXCLUDED]
    dim = Dimension(name, sorted(groups, key=lambda g: (g.status == EXCLUDED, -g.rate)), unknown)
    if not eligible:
        return dim

    ref = max(eligible, key=lambda g: g.rate)
    dim.reference = ref.name
    for g in groups:
        g.impact_ratio = g.rate / ref.rate if ref.rate else 1.0
        if g is ref:
            g.status = REFERENCE
            continue
        g.p_value = two_proportion_p(g.selected, g.n, ref.selected, ref.n)
        if g.status == EXCLUDED:
            continue
        if g.impact_ratio < threshold:
            g.status = ADVERSE if g.p_value < alpha else WATCH
    return dim


def run(data: Dataset, threshold: float = 0.8, alpha: float = 0.05,
        min_share: float = 0.02, intersections: bool = True) -> Audit:
    """Audit every attribute on its own, plus their full intersection."""
    plan = [(a, [a]) for a in data.attributes]
    if intersections and len(data.attributes) > 1:
        plan.append((" × ".join(data.attributes), list(data.attributes)))

    dims = [audit_dimension(name, keys, data, threshold, alpha, min_share) for name, keys in plan]
    total = len(data.records)
    overall = sum(r.selected for r in data.records) / total
    return Audit(dims, total, overall, threshold, alpha, min_share, list(data.notes))
