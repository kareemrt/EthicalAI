"""Core audit: selection rates, impact ratios and verdicts per demographic group.

The method follows the two standards most automated-decision audits are held to:

* the EEOC "four-fifths rule" (29 CFR 1607.4D): a group selected at less than
  80% of the rate of the most-selected group shows evidence of adverse impact;
* NYC Local Law 144 bias audits: impact ratios per category *and* per
  intersection (e.g. sex x race), with a "scoring rate" for tools that output
  scores instead of yes/no decisions, and unknown categories reported separately.

On top of that, every ratio is paired with an exact significance test, so a
group is only called `adverse` when the gap is both large *and* unlikely to be
noise. Large-but-uncertain gaps are marked `review` instead of being hidden.
"""

import csv
from dataclasses import dataclass, field
from statistics import median

from .stats import fisher_exact, wilson

POSITIVE = {"1", "true", "t", "yes", "y", "selected", "hired", "pass", "passed",
            "advance", "advanced", "accept", "accepted", "approve", "approved"}
NEGATIVE = {"0", "false", "f", "no", "n", "rejected", "reject", "declined", "deny",
            "denied", "fail", "failed"}
UNKNOWN = "(unknown)"
JOIN = " × "

# Verdicts, from best to worst. `excluded` groups are reported but not judged.
REFERENCE, PASS, REVIEW, ADVERSE, EXCLUDED = "reference", "pass", "review", "adverse", "excluded"


@dataclass(frozen=True)
class Group:
    name: str
    total: int
    selected: int
    share: float                   # fraction of all audited rows
    rate: float                    # selection (or scoring) rate
    ci: tuple[float, float]        # 95% Wilson interval for `rate`
    impact_ratio: float | None     # rate / reference rate
    p_value: float | None          # Fisher exact test vs. the reference group
    status: str
    note: str = ""


@dataclass(frozen=True)
class Audit:
    attribute: str
    groups: list[Group]
    reference: str | None

    def with_status(self, *statuses: str) -> list[Group]:
        return [g for g in self.groups if g.status in statuses]


@dataclass
class Report:
    source: str
    outcome: str
    mode: str                      # "binary" or "score"
    rows: int                      # rows audited
    dropped: int                   # rows skipped (missing / unreadable outcome)
    threshold: float
    alpha: float
    min_share: float
    cutoff: float | None = None    # median score, in score mode
    audits: list[Audit] = field(default_factory=list)

    @property
    def adverse(self) -> list[tuple[str, Group]]:
        return [(a.attribute, g) for a in self.audits for g in a.with_status(ADVERSE)]

    @property
    def review(self) -> list[tuple[str, Group]]:
        return [(a.attribute, g) for a in self.audits for g in a.with_status(REVIEW)]


def load_csv(path: str) -> list[dict[str, str]]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _to_bool(value: str) -> bool | None:
    v = value.strip().lower()
    return True if v in POSITIVE else False if v in NEGATIVE else None


def _to_float(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def audit_attribute(name: str, labels: list[str], outcomes: list[bool], *,
                    threshold: float = 0.8, alpha: float = 0.05, min_share: float = 0.02) -> Audit:
    """Audit one attribute: `labels[i]` is person i's group, `outcomes[i]` whether they were selected."""
    counts: dict[str, list[int]] = {}
    for label, hit in zip(labels, outcomes):
        c = counts.setdefault(label, [0, 0])
        c[0] += 1
        c[1] += hit
    n_all = len(labels)

    def excluded_reason(label: str, total: int) -> str:
        if UNKNOWN in label.split(JOIN):
            return "category unknown"
        if total / n_all < min_share:
            return f"under {min_share:.0%} of sample"
        return ""

    judged = {k: v for k, v in counts.items() if not excluded_reason(k, v[0])}
    ref = max(judged, key=lambda k: (judged[k][1] / judged[k][0], judged[k][0]), default=None)
    ref_total, ref_sel = counts[ref] if ref else (0, 0)
    ref_rate = ref_sel / ref_total if ref_total else 0.0

    groups = []
    for label, (total, sel) in counts.items():
        rate = sel / total
        reason = excluded_reason(label, total)
        ir = rate / ref_rate if ref_rate else None
        p = None
        if reason:
            status = EXCLUDED
        elif label == ref:
            status = REFERENCE
        else:
            p = fisher_exact(sel, total - sel, ref_sel, ref_total - ref_sel)
            if ir is None or ir >= threshold:
                status = PASS
            else:
                status = ADVERSE if p < alpha else REVIEW
                if status == REVIEW:
                    reason = "gap not statistically significant; collect more data"
        groups.append(Group(label, total, sel, total / n_all, rate, wilson(sel, total),
                            None if status == EXCLUDED else ir, p, status, reason))

    order = {REFERENCE: 0, PASS: 1, REVIEW: 1, ADVERSE: 1, EXCLUDED: 2}
    groups.sort(key=lambda g: (order[g.status], -g.rate, g.name))
    return Audit(name, groups, ref)


def run(rows: list[dict[str, str]], outcome: str, attributes: list[str], *,
        score: bool = False, intersect: bool = False, threshold: float = 0.8,
        alpha: float = 0.05, min_share: float = 0.02, source: str = "data") -> Report:
    """Audit `rows` (dicts, e.g. from `load_csv`) for adverse impact on each attribute."""
    if not rows:
        raise ValueError("no rows to audit")
    missing = [c for c in [outcome, *attributes] if c not in rows[0]]
    if missing:
        raise ValueError(f"column(s) not found: {', '.join(missing)}. "
                         f"Available: {', '.join(rows[0])}")

    parse = _to_float if score else _to_bool
    kept = [(r, v) for r in rows if (v := parse(r[outcome] or "")) is not None]
    if not kept:
        raise ValueError(f"no readable values in outcome column '{outcome}'")

    cutoff = None
    if score:  # NYC LL144 "scoring rate": share of a group scoring above the sample median
        cutoff = median(v for _, v in kept)
        outcomes = [v > cutoff for _, v in kept]
    else:
        outcomes = [v for _, v in kept]

    def label(row: dict[str, str], col: str) -> str:
        return (row[col] or "").strip() or UNKNOWN

    report = Report(source, outcome, "score" if score else "binary", len(kept),
                    len(rows) - len(kept), threshold, alpha, min_share, cutoff)
    opts = dict(threshold=threshold, alpha=alpha, min_share=min_share)
    for col in attributes:
        report.audits.append(audit_attribute(col, [label(r, col) for r, _ in kept], outcomes, **opts))
    if intersect and len(attributes) > 1:
        labels = [JOIN.join(label(r, c) for c in attributes) for r, _ in kept]
        report.audits.append(audit_attribute(JOIN.join(attributes), labels, outcomes, **opts))
    return report
