"""The audit itself: per-group rates, impact ratios, error-rate gaps, findings."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations

from .data import UNKNOWN, binarize, group_key, to_bool
from .stats import two_prop_pvalue, wilson


@dataclass
class Group:
    name: str
    n: int
    share: float
    selected: int
    rate: float
    ci: tuple[float, float]
    impact_ratio: float | None = None  # rate / reference rate
    p_value: float | None = None       # vs. reference group
    tpr: float | None = None           # true-positive rate (needs labels)
    fpr: float | None = None           # false-positive rate (needs labels)
    excluded: str | None = None        # why it was left out of comparisons


@dataclass
class Attribute:
    name: str
    reference: str | None
    groups: list[Group]


@dataclass
class Finding:
    level: str  # "fail" | "warn" | "info"
    attribute: str
    group: str
    message: str


@dataclass
class Config:
    attrs: list[str]
    pred: str
    label: str | None = None
    threshold: float | None = None
    intersections: bool = False  # add pairwise groups, e.g. gender × race
    ratio: float = 0.8       # four-fifths rule
    alpha: float = 0.05      # significance level
    min_share: float = 0.02  # groups below this share are reported, not judged
    tpr_gap: float = 0.10    # max tolerated equal-opportunity gap


@dataclass
class Audit:
    config: Config
    rows: int
    decision_rule: str
    overall_rate: float
    attributes: list[Attribute] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        levels = {f.level for f in self.findings}
        return "FAIL" if "fail" in levels else "WARN" if "warn" in levels else "PASS"

    def to_dict(self) -> dict:
        return {"verdict": self.verdict, **asdict(self)}


def _rate(num: int, den: int) -> float | None:
    return num / den if den else None


def _audit_attribute(name, keys, decided, labels, cfg, findings) -> Attribute:
    total = len(keys)
    buckets: dict[str, list[int]] = {}
    for i, k in enumerate(keys):
        buckets.setdefault(k, []).append(i)

    groups = []
    for g, idx in sorted(buckets.items(), key=lambda kv: -len(kv[1])):
        sel = sum(decided[i] for i in idx)
        grp = Group(g, len(idx), len(idx) / total, sel, sel / len(idx), wilson(sel, len(idx)))
        if labels is not None:
            pos = [i for i in idx if labels[i]]
            neg = [i for i in idx if not labels[i]]
            grp.tpr = _rate(sum(decided[i] for i in pos), len(pos))
            grp.fpr = _rate(sum(decided[i] for i in neg), len(neg))
        if g == UNKNOWN:
            grp.excluded = "unknown category"
        elif grp.share < cfg.min_share:
            grp.excluded = f"under {cfg.min_share:.0%} of sample"
        groups.append(grp)

    judged = [g for g in groups if not g.excluded]
    ref = max(judged, key=lambda g: g.rate, default=None)
    skipped = [g for g in groups if g.excluded]
    if skipped:
        findings.append(Finding("info", name, ", ".join(g.name for g in skipped),
                                "Reported but not judged: " + "; ".join(f"{g.name} ({g.excluded}, n={g.n})"
                                                                       for g in skipped) + "."))
    if ref is None or ref.rate == 0:
        return Attribute(name, ref.name if ref else None, groups)

    best_tpr = max((g.tpr for g in judged if g.tpr is not None), default=None)
    for g in judged:
        g.impact_ratio = g.rate / ref.rate
        g.p_value = two_prop_pvalue(g.selected, g.n, ref.selected, ref.n)
        if g is ref:
            continue
        if g.impact_ratio < cfg.ratio:
            significant = g.p_value < cfg.alpha
            findings.append(Finding(
                "fail" if significant else "warn", name, g.name,
                f"Selected at {g.rate:.1%} vs {ref.rate:.1%} for {ref.name} "
                f"(impact ratio {g.impact_ratio:.2f} < {cfg.ratio:.2f}; p={g.p_value:.3g}"
                + ("" if significant else ", not statistically significant - collect more data") + ")."))
        if best_tpr is not None and g.tpr is not None and best_tpr - g.tpr > cfg.tpr_gap:
            findings.append(Finding(
                "warn", name, g.name,
                f"Qualified candidates are selected {g.tpr:.1%} of the time vs {best_tpr:.1%} "
                f"for the best-served group (equal-opportunity gap {best_tpr - g.tpr:.2f})."))
    return Attribute(name, ref.name, groups)


def audit(rows: list[dict[str, str]], cfg: Config) -> Audit:
    """Run a full bias audit over ``rows`` according to ``cfg``."""
    if not rows:
        raise ValueError("no rows to audit")
    missing = [c for c in [*cfg.attrs, cfg.pred, cfg.label] if c and c not in rows[0]]
    if missing:
        raise ValueError(f"column(s) not found: {', '.join(missing)}; have: {', '.join(rows[0])}")

    decided, rule = binarize([r[cfg.pred] for r in rows], cfg.threshold)
    labels = [to_bool(r[cfg.label]) for r in rows] if cfg.label else None
    result = Audit(cfg, len(rows), rule, sum(decided) / len(rows))

    sets = [[a] for a in cfg.attrs]
    if cfg.intersections and len(cfg.attrs) > 1:
        sets += [list(c) for c in combinations(cfg.attrs, 2)]
    for attrs in sets:
        keys = [group_key(r, attrs) for r in rows]
        result.attributes.append(
            _audit_attribute(" × ".join(attrs), keys, decided, labels, cfg, result.findings))

    order = {"fail": 0, "warn": 1, "info": 2}
    result.findings.sort(key=lambda f: order[f.level])
    return result
