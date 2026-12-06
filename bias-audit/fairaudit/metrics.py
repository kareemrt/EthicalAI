"""Fairness metrics: selection rate, impact ratio, significance, error-rate gaps.

Definitions follow the US EEOC Uniform Guidelines (four-fifths rule) and the
NYC Local Law 144 bias-audit rules:

  selection rate  = selected / total, per category
  impact ratio    = category rate / rate of the most-selected category

A category is flagged when its impact ratio falls below the threshold
(default 0.8). Because small groups produce noisy ratios, each flag is paired
with a two-proportion z-test so reviewers can tell a real gap from chance.
"""

from dataclasses import dataclass, field
from math import erf, sqrt

PASS, WARN, FAIL, EXCLUDED = "pass", "warn", "fail", "excluded"


@dataclass
class GroupResult:
    group: str
    n: int
    selected: int
    share: float                 # fraction of all records in this category
    rate: float                  # selection rate
    impact_ratio: float | None   # None if excluded or no reference
    p_value: float | None        # vs. the reference category
    tpr: float | None = None     # true-positive rate (needs labels)
    fpr: float | None = None     # false-positive rate (needs labels)
    status: str = PASS
    notes: list = field(default_factory=list)


@dataclass
class Audit:
    attribute: str               # e.g. "sex" or "sex × race"
    reference: str | None        # most-selected category
    groups: list                 # list[GroupResult]

    @property
    def status(self) -> str:
        found = {g.status for g in self.groups}
        return FAIL if FAIL in found else WARN if WARN in found else PASS


def _p_value(x1, n1, x2, n2):
    """Two-sided p-value for a difference between two proportions."""
    if n1 == 0 or n2 == 0:
        return None
    pooled = (x1 + x2) / (n1 + n2)
    se = sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = abs(x1 / n1 - x2 / n2) / se
    return 2 * (1 - 0.5 * (1 + erf(z / sqrt(2))))


def _ratio(num, den):
    return num / den if den else None


def audit_attribute(records, key, name, threshold=0.8, min_share=0.02,
                    alpha=0.05, max_gap=0.1):
    """Audit one attribute. `key(record)` returns the record's category."""
    buckets = {}
    for r in records:
        buckets.setdefault(key(r), []).append(r)

    total = len(records)
    results = []
    for cat, rows in sorted(buckets.items()):
        sel = sum(r["selected"] for r in rows)
        pos = [r for r in rows if r["label"] is True]
        neg = [r for r in rows if r["label"] is False]
        results.append(GroupResult(
            group=cat, n=len(rows), selected=sel,
            share=len(rows) / total, rate=sel / len(rows),
            impact_ratio=None, p_value=None,
            tpr=_ratio(sum(r["selected"] for r in pos), len(pos)),
            fpr=_ratio(sum(r["selected"] for r in neg), len(neg)),
        ))

    # Tiny categories are reported but not scored (LL144 allows excluding <2%).
    for g in results:
        if g.share < min_share:
            g.status = EXCLUDED
            g.notes.append(f"under {min_share:.0%} of records; not scored")

    scored = [g for g in results if g.status != EXCLUDED]
    ref = max(scored, key=lambda g: g.rate, default=None)
    if ref is None or ref.rate == 0:
        return Audit(name, None, results)

    best_tpr = max((g.tpr for g in scored if g.tpr is not None), default=None)

    for g in scored:
        g.impact_ratio = g.rate / ref.rate
        if g is ref:
            continue
        g.p_value = _p_value(g.selected, g.n, ref.selected, ref.n)
        if g.impact_ratio < threshold:
            significant = g.p_value is not None and g.p_value < alpha
            g.status = FAIL if significant else WARN
            g.notes.append(
                f"impact ratio {g.impact_ratio:.2f} < {threshold}"
                + ("" if significant else " (not statistically significant)"))
        if best_tpr is not None and g.tpr is not None and best_tpr - g.tpr > max_gap:
            g.status = FAIL if g.status == FAIL else WARN
            g.notes.append(
                f"qualified candidates selected {best_tpr - g.tpr:.0%} less often")

    return Audit(name, ref.group, results)


def audit(records, attributes, intersectional=True, **options):
    """Audit each attribute, plus their intersection when there are 2+."""
    audits = [audit_attribute(records, lambda r, a=a: r["groups"][a], a, **options)
              for a in attributes]
    if intersectional and len(attributes) > 1:
        audits.append(audit_attribute(
            records,
            lambda r: " · ".join(r["groups"][a] for a in attributes),
            " × ".join(attributes), **options))
    return audits
