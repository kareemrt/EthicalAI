"""Core fairness math: selection rates, impact ratios, significance.

Everything here is pure and dependency-free so it can be read, tested
and audited line by line. Terminology follows the EEOC Uniform Guidelines
(29 CFR 1607.4(D)) and NYC Local Law 144 bias-audit rules.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import ceil, erf, sqrt
from typing import Iterable, Sequence

FOUR_FIFTHS = 0.8      # impact ratio below this suggests adverse impact
ALPHA = 0.05           # significance level for the two-proportion z-test
MIN_SHARE = 0.02       # LL144 lets categories under 2% of the data be excluded
UNKNOWN = "(unknown)"  # missing demographic data is reported, never imputed


@dataclass(frozen=True)
class GroupResult:
    group: str
    n: int
    selected: int
    rate: float
    impact_ratio: float | None  # None when the group is excluded
    p_value: float | None       # vs. the most-favoured group
    shortfall: int              # extra selections needed to reach 4/5ths
    status: str                 # reference | ok | review | adverse | excluded


@dataclass(frozen=True)
class AttributeAudit:
    attribute: str
    total: int
    reference: str
    groups: list[GroupResult]

    @property
    def flagged(self) -> list[GroupResult]:
        return [g for g in self.groups if g.status in ("adverse", "review")]


def two_proportion_p(x1: int, n1: int, x2: int, n2: int) -> float:
    """Two-sided p-value for H0: p1 == p2 (pooled normal approximation)."""
    if n1 == 0 or n2 == 0:
        return 1.0
    pooled = (x1 + x2) / (n1 + n2)
    se = sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = abs(x1 / n1 - x2 / n2) / se
    return 2 * (1 - 0.5 * (1 + erf(z / sqrt(2))))


def classify(ratio: float, p: float) -> str:
    """Combine practical (4/5ths) and statistical significance.

    adverse -> below 4/5ths AND statistically significant: act on this.
    review  -> below 4/5ths but could be noise (small n): investigate.
    ok      -> at or above 4/5ths.
    """
    if ratio >= FOUR_FIFTHS:
        return "ok"
    return "adverse" if p < ALPHA else "review"


def audit_attribute(
    attribute: str,
    labels: Sequence[str],
    outcomes: Sequence[bool],
    min_share: float = MIN_SHARE,
) -> AttributeAudit:
    """Audit one protected attribute (or an intersection of several)."""
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for label, hit in zip(labels, outcomes):
        counts[label][0] += 1
        counts[label][1] += hit
    total = len(labels)

    def eligible(g: str) -> bool:
        return g != UNKNOWN and counts[g][0] / total >= min_share

    pool = [g for g in counts if eligible(g)]
    if not pool:
        raise ValueError(f"No group in '{attribute}' is large enough to audit.")
    ref = max(pool, key=lambda g: (counts[g][1] / counts[g][0], counts[g][0]))
    ref_n, ref_x = counts[ref]
    ref_rate = ref_x / ref_n

    results = []
    for g, (n, x) in counts.items():
        rate = x / n
        if not eligible(g):
            results.append(GroupResult(g, n, x, rate, None, None, 0, "excluded"))
            continue
        ratio = rate / ref_rate if ref_rate else 1.0
        p = two_proportion_p(x, n, ref_x, ref_n)
        need = max(0, ceil(FOUR_FIFTHS * ref_rate * n - 1e-9) - x)
        status = "reference" if g == ref else classify(ratio, p)
        results.append(GroupResult(g, n, x, rate, ratio, p, need, status))

    order = {"adverse": 0, "review": 1, "ok": 2, "reference": 3, "excluded": 4}
    results.sort(key=lambda r: (order[r.status], r.impact_ratio or 0, r.group))
    return AttributeAudit(attribute, total, ref, results)


def median_split(scores: Iterable[float]) -> list[bool]:
    """LL144 'scoring rate': an individual is 'selected' if above the median."""
    values = list(scores)
    s = sorted(values)
    mid = len(s) // 2
    median = s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2
    return [v > median for v in values]
