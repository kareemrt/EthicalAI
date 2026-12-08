"""The audit itself: selection rates, impact ratios, significance, error rates.

Method (mirrors the EEOC "four-fifths rule" and NYC Local Law 144 bias audits):

1. For every category of every protected attribute, compute the selection rate.
2. The category with the highest rate is the reference.
3. Impact ratio = category rate / reference rate. Below 0.80 signals adverse impact.
4. A significance test (z or Fisher) tells you whether the gap could be chance.
5. Categories under ``min_share`` of the data are reported but not flagged,
   because ratios on tiny groups are too noisy to act on.
6. If ground-truth labels are supplied, true/false positive rates per group show
   whether the system's *errors* fall unequally (equal opportunity).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import combinations
from typing import List, Optional

from .stats import compare_rates, wilson_interval

INTERSECTION_SEP = " × "


@dataclass
class GroupResult:
    group: str
    n: int
    selected: int
    share: float
    ci: tuple
    impact_ratio: float = 1.0
    p_value: Optional[float] = None
    test: Optional[str] = None
    small: bool = False
    tpr: Optional[float] = None
    fpr: Optional[float] = None

    @property
    def rate(self):
        return self.selected / self.n if self.n else 0.0


@dataclass
class Audit:
    attribute: str
    groups: List[GroupResult]
    reference: str
    unknown: int
    threshold: float
    alpha: float

    def status(self, g):
        """One word describing a group: reference / excluded / adverse / ok."""
        if g.group == self.reference:
            return "reference"
        if g.small:
            return "excluded"
        return "adverse" if g.impact_ratio < self.threshold else "ok"

    def significant(self, g):
        return g.p_value is not None and g.p_value < self.alpha

    @property
    def flagged(self):
        return [g for g in self.groups if self.status(g) == "adverse"]

    @property
    def min_ratio(self):
        eligible = [g.impact_ratio for g in self.groups if not g.small]
        return min(eligible) if eligible else 1.0


@dataclass
class Report:
    total: int
    selected: int
    mode: str
    audits: List[Audit] = field(default_factory=list)
    has_labels: bool = False

    @property
    def flagged(self):
        return [(a, g) for a in self.audits for g in a.flagged]

    @property
    def significant(self):
        return [(a, g) for a, g in self.flagged if a.significant(g)]

    @property
    def passed(self):
        return not self.flagged


def _rate(hits, n):
    return hits / n if n else None


def _audit_attribute(name, keys, records, threshold, alpha, min_share):
    buckets, unknown = defaultdict(list), 0
    for r in records:
        values = [r.groups.get(k) for k in keys]
        if any(v is None for v in values):
            unknown += 1
        else:
            buckets[INTERSECTION_SEP.join(values)].append(r)

    known = sum(len(v) for v in buckets.values()) or 1
    results = []
    for group, rows in buckets.items():
        hits = sum(r.selected for r in rows)
        g = GroupResult(group, len(rows), hits, len(rows) / known, wilson_interval(hits, len(rows)))
        g.small = g.share < min_share
        labelled = [r for r in rows if r.label is not None]
        if labelled:
            pos = [r for r in labelled if r.label]
            neg = [r for r in labelled if not r.label]
            g.tpr = _rate(sum(r.selected for r in pos), len(pos))
            g.fpr = _rate(sum(r.selected for r in neg), len(neg))
        results.append(g)

    if not results:
        return Audit(name, [], "", unknown, threshold, alpha)

    # Reference = highest selection rate among groups large enough to trust.
    pool = [g for g in results if not g.small] or results
    ref = max(pool, key=lambda g: (g.rate, g.n))
    for g in results:
        g.impact_ratio = g.rate / ref.rate if ref.rate else 1.0
        if g is not ref:
            g.p_value, g.test = compare_rates(g.selected, g.n, ref.selected, ref.n)

    results.sort(key=lambda g: (-g.rate, g.group))
    return Audit(name, results, ref.group, unknown, threshold, alpha)


def audit(records, groups, mode="outcome", threshold=0.8, alpha=0.05,
          min_share=0.02, depth=2):
    """Run a full bias audit over ``records`` for each attribute in ``groups``.

    ``depth`` controls intersectional analysis: 1 audits each attribute alone,
    2 (default) adds every pair — e.g. sex × race, as Local Law 144 requires —
    and so on. Deeper splits get small fast; most groups end up excluded.
    """
    attrs = [(g, [g]) for g in groups]
    for size in range(2, min(depth, len(groups)) + 1):
        for combo in combinations(groups, size):
            attrs.append((INTERSECTION_SEP.join(combo), list(combo)))

    return Report(
        total=len(records),
        selected=sum(r.selected for r in records),
        mode=mode,
        audits=[_audit_attribute(n, k, records, threshold, alpha, min_share) for n, k in attrs],
        has_labels=any(r.label is not None for r in records),
    )
