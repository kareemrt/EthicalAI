"""Fairness statistics: selection rates, impact ratios, significance, error rates.

Everything here is pure Python and works on plain lists of `Record`s, so the
math can be read, tested and verified without any data-science stack.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from math import erfc, sqrt

from .data import Record

FOUR_FIFTHS = 0.8   # EEOC "four-fifths rule" threshold for impact ratios
ALPHA = 0.05        # significance level for the two-proportion z-test
MIN_SHARE = 0.02    # NYC LL144 lets categories under 2% be excluded from the ratio baseline


@dataclass
class GroupResult:
    name: str
    n: int
    selected: int
    share: float                     # fraction of all records in this group
    impact_ratio: float = 1.0        # rate / reference rate
    p_value: float | None = None     # vs. reference group (None for the reference itself)
    tpr: float | None = None         # true-positive rate, needs ground-truth labels
    fpr: float | None = None         # false-positive rate, needs ground-truth labels
    small: bool = False              # below MIN_SHARE: reported, never a baseline

    @property
    def rate(self) -> float:
        return self.selected / self.n if self.n else 0.0

    @property
    def status(self) -> str:
        """`adverse` = below threshold AND statistically significant;
        `watch` = below threshold but evidence is weak (small or noisy);
        `ok` otherwise."""
        if self.impact_ratio >= FOUR_FIFTHS:
            return "ok"
        if self.small or self.p_value is None or self.p_value >= ALPHA:
            return "watch"
        return "adverse"


@dataclass
class Audit:
    attribute: str
    groups: list[GroupResult]
    reference: str
    notes: list[str] = field(default_factory=list)

    @property
    def worst(self) -> GroupResult:
        return min(self.groups, key=lambda g: g.impact_ratio)

    @property
    def has_adverse(self) -> bool:
        return any(g.status == "adverse" for g in self.groups)

    @property
    def tpr_gap(self) -> float | None:
        """Equal-opportunity gap: spread of true-positive rates across groups."""
        rates = [g.tpr for g in self.groups if g.tpr is not None and not g.small]
        return max(rates) - min(rates) if len(rates) > 1 else None


def two_proportion_p(x1: int, n1: int, x2: int, n2: int) -> float:
    """Two-sided p-value of a pooled two-proportion z-test."""
    if not (n1 and n2):
        return 1.0
    pooled = (x1 + x2) / (n1 + n2)
    se = sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (x1 / n1 - x2 / n2) / se
    return erfc(abs(z) / sqrt(2))


def audit(records: list[Record], attribute: str) -> Audit:
    """Compute per-group selection and error statistics for one attribute."""
    buckets: dict[str, list[Record]] = defaultdict(list)
    for r in records:
        buckets[r.groups[attribute]].append(r)

    total = len(records)
    groups = []
    for name, rows in sorted(buckets.items()):
        g = GroupResult(
            name=name,
            n=len(rows),
            selected=sum(r.selected for r in rows),
            share=len(rows) / total,
        )
        g.small = g.share < MIN_SHARE or "(unknown)" in name
        g.tpr, g.fpr = _error_rates(rows)
        groups.append(g)

    candidates = [g for g in groups if not g.small] or groups
    ref = max(candidates, key=lambda g: g.rate)
    for g in groups:
        g.impact_ratio = g.rate / ref.rate if ref.rate else 1.0
        if g is not ref:
            g.p_value = two_proportion_p(g.selected, g.n, ref.selected, ref.n)

    notes = []
    if small := [g.name for g in groups if g.small]:
        notes.append(f"Excluded from baseline (<{MIN_SHARE:.0%} of data or unknown): {', '.join(small)}")
    return Audit(attribute, groups, ref.name, notes)


def _error_rates(rows: list[Record]) -> tuple[float | None, float | None]:
    labelled = [r for r in rows if r.qualified is not None]
    if not labelled:
        return None, None
    pos = [r for r in labelled if r.qualified]
    neg = [r for r in labelled if not r.qualified]
    tpr = sum(r.selected for r in pos) / len(pos) if pos else None
    fpr = sum(r.selected for r in neg) / len(neg) if neg else None
    return tpr, fpr
