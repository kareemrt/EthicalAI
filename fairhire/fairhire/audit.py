"""Core audit: selection rates, impact ratios and significance per category."""

from collections import Counter
from dataclasses import dataclass, field

from .data import Dataset
from .stats import fisher_exact

# Status labels, from best to worst.
REFERENCE, OK, WATCH, FLAG, EXCLUDED = "reference", "ok", "watch", "flag", "excluded"


@dataclass(frozen=True)
class Settings:
    threshold: float = 0.8   # EEOC "four-fifths rule"
    alpha: float = 0.05      # significance level for Fisher's exact test
    min_share: float = 0.02  # LL144 lets auditors exclude categories under 2%


@dataclass(frozen=True)
class GroupResult:
    category: str
    n: int
    positives: int
    rate: float
    impact_ratio: float | None
    p_value: float | None
    status: str


@dataclass(frozen=True)
class DimensionResult:
    name: str
    groups: list[GroupResult]
    unknown: int
    reference: str | None

    @property
    def worst(self) -> str:
        statuses = {g.status for g in self.groups}
        return next((s for s in (FLAG, WATCH) if s in statuses), OK)


@dataclass(frozen=True)
class Audit:
    dataset: Dataset
    settings: Settings
    dimensions: list[DimensionResult] = field(default_factory=list)

    @property
    def flags(self) -> list[tuple[str, GroupResult]]:
        return [(d.name, g) for d in self.dimensions for g in d.groups if g.status == FLAG]

    @property
    def watches(self) -> list[tuple[str, GroupResult]]:
        return [(d.name, g) for d in self.dimensions for g in d.groups if g.status == WATCH]


def _classify(ratio: float, p: float, s: Settings) -> str:
    below, significant = ratio < s.threshold, p < s.alpha
    if below and significant:
        return FLAG   # large gap, unlikely to be chance
    if below or significant:
        return WATCH  # gap without evidence yet, or small-but-real gap
    return OK


def _dimension(ds: Dataset, name: str, s: Settings) -> DimensionResult:
    totals, hits = Counter(), Counter()
    for r in ds.records:
        cat = r.groups[name]
        totals[cat] += 1
        hits[cat] += r.positive
    unknown = totals.pop(None, 0)
    hits.pop(None, None)
    known = sum(totals.values())

    rates = {c: hits[c] / totals[c] for c in totals}
    eligible = [c for c in totals if totals[c] / known >= s.min_share]
    ref = max(eligible, key=lambda c: (rates[c], totals[c]), default=None)
    ref_rate = rates[ref] if ref else 0.0

    groups = []
    for cat in sorted(totals, key=lambda c: (c not in eligible, -rates[c], c)):
        n, pos = totals[cat], hits[cat]
        if cat not in eligible or ref_rate == 0:
            ratio = p = None
            status = EXCLUDED if cat not in eligible else OK
        elif cat == ref:
            ratio, p, status = 1.0, None, REFERENCE
        else:
            ratio = rates[cat] / ref_rate
            p = fisher_exact(pos, n - pos, hits[ref], totals[ref] - hits[ref])
            status = _classify(ratio, p, s)
        groups.append(GroupResult(cat, n, pos, rates[cat], ratio, p, status))

    return DimensionResult(name, groups, unknown, ref)


def run(ds: Dataset, settings: Settings | None = None) -> Audit:
    s = settings or Settings()
    return Audit(ds, s, [_dimension(ds, d, s) for d in ds.dimensions])
