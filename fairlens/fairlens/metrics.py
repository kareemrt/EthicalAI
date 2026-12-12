"""Fairness metrics for binary decisions (hire / reject, approve / deny, ...).

Pure standard library. Every function here is deterministic and side-effect free,
so it is easy to test and easy to reason about in an audit.

Core idea: split decisions by a protected attribute, compare each group's
selection rate with the most-selected group (the "impact ratio" used by the
EEOC four-fifths rule and NYC Local Law 144), and back every flag with a
confidence interval and a significance test so small samples don't cry wolf.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

TRUTHY = {"1", "true", "t", "yes", "y", "selected", "hired", "approved", "accept", "accepted", "pass"}

PASS, WARN, FAIL = "PASS", "WARN", "FAIL"


def is_positive(value: object) -> bool:
    """Interpret a CSV cell as a positive (selected) outcome."""
    return str(value).strip().lower() in TRUTHY


def wilson_interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for a proportion k/n. Robust for small n."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def two_proportion_p(k1: int, n1: int, k2: int, n2: int) -> float:
    """Two-sided p-value for H0: rate1 == rate2 (pooled z-test)."""
    if n1 == 0 or n2 == 0:
        return 1.0
    pooled = (k1 + k2) / (n1 + n2)
    se = math.sqrt(pooled * (1 - pooled) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0
    z = (k1 / n1 - k2 / n2) / se
    return math.erfc(abs(z) / math.sqrt(2))


def _rate(k: int, n: int) -> float | None:
    return k / n if n else None


@dataclass
class GroupStats:
    group: str
    n: int
    selected: int
    rate: float
    ci: tuple[float, float]
    impact_ratio: float = 1.0
    p_value: float = 1.0
    tpr: float | None = None  # selection rate among truly qualified
    fpr: float | None = None  # selection rate among truly unqualified
    flags: list[str] = field(default_factory=list)

    @property
    def status(self) -> str:
        if "adverse-impact" in self.flags and "significant" in self.flags:
            return FAIL
        return WARN if self.flags else PASS


@dataclass
class AttributeAudit:
    attribute: str
    groups: list[GroupStats]
    reference: str
    overall_rate: float

    @property
    def status(self) -> str:
        states = {g.status for g in self.groups}
        return FAIL if FAIL in states else WARN if WARN in states else PASS


@dataclass
class Audit:
    outcome: str
    n: int
    threshold: float
    attributes: list[AttributeAudit]

    @property
    def status(self) -> str:
        states = {a.status for a in self.attributes}
        return FAIL if FAIL in states else WARN if WARN in states else PASS


def audit_attribute(
    rows: list[dict],
    attribute: str,
    outcome: str,
    label: str | None = None,
    threshold: float = 0.8,
    min_n: int = 30,
    alpha: float = 0.05,
    eo_tolerance: float = 0.10,
) -> AttributeAudit:
    """Audit one protected attribute. `attribute` may join columns with '+'
    (e.g. "gender+age_band") for intersectional analysis."""
    cols = attribute.split("+")
    buckets: dict[str, list[int]] = {}  # group -> [n, selected, pos, sel|pos, neg, sel|neg]
    for row in rows:
        key = " / ".join(str(row.get(c, "")).strip() or "(blank)" for c in cols)
        b = buckets.setdefault(key, [0, 0, 0, 0, 0, 0])
        sel = is_positive(row[outcome])
        b[0] += 1
        b[1] += sel
        if label:
            if is_positive(row[label]):
                b[2] += 1
                b[3] += sel
            else:
                b[4] += 1
                b[5] += sel

    groups = []
    for name, (n, k, pos, sp, neg, sn) in buckets.items():
        groups.append(GroupStats(
            group=name, n=n, selected=k, rate=k / n, ci=wilson_interval(k, n),
            tpr=_rate(sp, pos) if label else None,
            fpr=_rate(sn, neg) if label else None,
        ))

    # Reference = highest selection rate among adequately sized groups (LL144 convention).
    eligible = [g for g in groups if g.n >= min_n] or groups
    ref = max(eligible, key=lambda g: g.rate)

    for g in groups:
        g.impact_ratio = g.rate / ref.rate if ref.rate else 1.0
        if g is ref:
            continue
        g.p_value = two_proportion_p(g.selected, g.n, ref.selected, ref.n)
        if g.impact_ratio < threshold:
            g.flags.append("adverse-impact")
            if g.p_value < alpha:
                g.flags.append("significant")
        if g.tpr is not None and ref.tpr is not None and ref.tpr - g.tpr > eo_tolerance:
            g.flags.append("equal-opportunity-gap")
    for g in groups:
        if g.n < min_n:
            g.flags.append("small-sample")

    groups.sort(key=lambda g: -g.rate)
    total = sum(g.n for g in groups)
    overall = sum(g.selected for g in groups) / total if total else 0.0
    return AttributeAudit(attribute, groups, ref.group, overall)


def audit(rows: list[dict], attributes: list[str], outcome: str, **kw) -> Audit:
    """Audit several attributes against one decision column."""
    if not rows:
        raise ValueError("dataset is empty")
    missing = {c for a in attributes for c in a.split("+")} | {outcome} | ({kw["label"]} if kw.get("label") else set())
    missing -= set(rows[0])
    if missing:
        raise KeyError(f"column(s) not found: {', '.join(sorted(missing))}")
    return Audit(
        outcome=outcome,
        n=len(rows),
        threshold=kw.get("threshold", 0.8),
        attributes=[audit_attribute(rows, a, outcome, **kw) for a in attributes],
    )
