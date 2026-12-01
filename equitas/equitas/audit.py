"""Core audit engine: turn rows of decisions into per-group fairness findings.

The method follows the two tests US regulators actually use for automated
decision tools:

* **Practical significance** - the impact ratio (a group's selection rate divided
  by the highest group's rate). Below 0.80 fails the EEOC "four-fifths rule";
  NYC Local Law 144 requires these ratios in published bias audits.
* **Statistical significance** - is the gap larger than chance? A gap only
  counts as adverse impact (``fail``) when it is both practically *and*
  statistically significant. Practical-only gaps are surfaced as ``warn``.
"""

from __future__ import annotations

import statistics
from dataclasses import asdict, dataclass, field
from itertools import combinations

from .stats import compare_rates, wilson

TRUE = {"1", "true", "yes", "y", "selected", "hired", "approved", "accepted", "pass", "advance"}
FALSE = {"0", "false", "no", "n", "rejected", "declined", "denied", "fail", ""}
UNKNOWN = "(unknown)"
RANK = {"ok": 0, "warn": 1, "fail": 2}


@dataclass
class Settings:
    impact_threshold: float = 0.80  # four-fifths rule
    alpha: float = 0.05             # significance level
    min_share: float = 0.02         # LL144 lets auditors set aside groups < 2% of data
    min_n: int = 30                 # below this, rates are too noisy to trust
    intersectional: bool = True


@dataclass
class Group:
    name: str
    n: int
    selected: int
    share: float
    rate: float
    ci: tuple[float, float]
    impact_ratio: float | None = None
    p_value: float | None = None
    status: str = "ok"
    notes: list[str] = field(default_factory=list)
    tpr: float | None = None  # only when ground-truth labels are supplied
    fpr: float | None = None

    @property
    def small(self) -> bool:
        return "small sample" in self.notes

    @property
    def trusted(self) -> bool:
        """Large enough and a real category: eligible as reference and for 'fail'."""
        return not self.notes


@dataclass
class Dimension:
    name: str
    groups: list[Group]
    reference: str
    tpr_gap: float | None = None  # equal opportunity difference
    fpr_gap: float | None = None

    @property
    def status(self) -> str:
        return max((g.status for g in self.groups), key=RANK.get, default="ok")

    @property
    def min_impact_ratio(self) -> float | None:
        ratios = [g.impact_ratio for g in self.groups if g.impact_ratio is not None and g.trusted]
        return min(ratios, default=None)


@dataclass
class Audit:
    source: str
    rows: int
    outcome_rule: str
    overall_rate: float
    dimensions: list[Dimension]
    settings: Settings

    @property
    def status(self) -> str:
        return max((d.status for d in self.dimensions), key=RANK.get, default="ok")

    @property
    def flagged(self) -> list[tuple[str, Group]]:
        return [(d.name, g) for d in self.dimensions for g in d.groups if g.status != "ok"]

    def to_dict(self) -> dict:
        out = asdict(self)
        out["status"] = self.status
        for d, raw in zip(self.dimensions, out["dimensions"]):
            raw["status"], raw["min_impact_ratio"] = d.status, d.min_impact_ratio
        return out


# --------------------------------------------------------------------------- #
# Outcome parsing


def resolve_outcomes(values: list[str], threshold: float | None = None) -> tuple[list[bool], str]:
    """Map raw outcome cells to selected / not selected.

    * ``threshold`` given -> numeric score >= threshold.
    * all values look boolean -> binary decision.
    * otherwise numeric scores -> LL144 "scoring rate": score above the sample median.
    """
    if threshold is not None:
        return [_num(v) >= threshold for v in values], f"score >= {threshold:g}"
    low = [v.strip().lower() for v in values]
    if all(v in TRUE or v in FALSE for v in low):
        return [v in TRUE for v in low], "binary decision"
    nums = [_num(v) for v in values]
    median = statistics.median(nums)
    return [x > median for x in nums], f"scoring rate (score > median {median:g})"


def _num(v: str) -> float:
    try:
        return float(v)
    except ValueError:
        raise ValueError(f"outcome value {v!r} is neither boolean nor numeric") from None


# --------------------------------------------------------------------------- #
# Audit


def run_audit(
    rows: list[dict[str, str]],
    outcome: str,
    attributes: list[str],
    label: str | None = None,
    threshold: float | None = None,
    settings: Settings | None = None,
    source: str = "",
) -> Audit:
    if not rows:
        raise ValueError("dataset is empty")
    missing = [c for c in [outcome, *attributes, *([label] if label else [])] if c not in rows[0]]
    if missing:
        raise ValueError(f"column(s) not found: {', '.join(missing)}. Available: {', '.join(rows[0])}")

    s = settings or Settings()
    selected, rule = resolve_outcomes([r[outcome] for r in rows], threshold)
    truth = resolve_outcomes([r[label] for r in rows])[0] if label else None

    def key(r: dict, cols: tuple[str, ...]) -> str:
        return " · ".join((r[c] or "").strip() or UNKNOWN for c in cols)

    combos = [(a,) for a in attributes]
    if s.intersectional and len(attributes) > 1:
        combos += [c for k in range(2, len(attributes) + 1) for c in combinations(attributes, k)]

    dims = [
        _dimension(" × ".join(cols), [key(r, cols) for r in rows], selected, truth, s)
        for cols in combos
    ]
    return Audit(source, len(rows), rule, sum(selected) / len(rows), dims, s)


def _dimension(name: str, keys: list[str], sel: list[bool], truth: list[bool] | None, s: Settings) -> Dimension:
    # counts per group: n, selected, positives, true positives, negatives, false positives
    counts: dict[str, list[int]] = {}
    for i, k in enumerate(keys):
        c = counts.setdefault(k, [0, 0, 0, 0, 0, 0])
        c[0] += 1
        c[1] += sel[i]
        if truth is not None:
            if truth[i]:
                c[2] += 1
                c[3] += sel[i]
            else:
                c[4] += 1
                c[5] += sel[i]

    total = len(keys)
    groups = []
    for k, (n, hit, pos, tp, neg, fp) in counts.items():
        g = Group(k, n, hit, n / total, hit / n, wilson(hit, n))
        if UNKNOWN in k:
            g.notes.append("unknown category")
        if n < s.min_n or g.share < s.min_share:
            g.notes.append("small sample")
        if truth is not None:
            g.tpr = tp / pos if pos else None
            g.fpr = fp / neg if neg else None
        groups.append(g)

    # Reference = highest-rate group we can trust (not tiny, not "unknown").
    trusted = [g for g in groups if g.trusted] or groups
    ref = max(trusted, key=lambda g: g.rate)

    for g in groups:
        g.impact_ratio = g.rate / ref.rate if ref.rate else None
        if g is ref:
            continue
        g.p_value = compare_rates(g.selected, g.n, ref.selected, ref.n)
        below = g.impact_ratio is not None and g.impact_ratio < s.impact_threshold
        if below and g.p_value < s.alpha and g.trusted:
            g.status = "fail"
        elif below:
            g.status = "warn"

    groups.sort(key=lambda g: (-g.rate, g.name))
    tprs = [g.tpr for g in groups if g.tpr is not None and g.trusted]
    fprs = [g.fpr for g in groups if g.fpr is not None and g.trusted]
    return Dimension(
        name,
        groups,
        ref.name,
        tpr_gap=max(tprs) - min(tprs) if len(tprs) > 1 else None,
        fpr_gap=max(fprs) - min(fprs) if len(fprs) > 1 else None,
    )
