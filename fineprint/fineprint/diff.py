"""Compare two versions of a policy: what got worse, what got better.

Companies often expand their rights quietly in a routine "we've updated our
terms" email. ``compare`` surfaces exactly which risks appeared, which
protections vanished, and the new sentences responsible.
"""
from __future__ import annotations

from dataclasses import dataclass

from .rules import GOOD, HIGH, LOW, MEDIUM
from .scan import Clause, Finding, Report

_RANK = {HIGH: 0, MEDIUM: 1, LOW: 2, GOOD: 3}
_GROUP = {"new-risk": 0, "lost-protection": 0, "reworded-risk": 1, "removed-risk": 2, "new-protection": 2}


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


@dataclass
class Change:
    finding: Finding
    kind: str  # "new-risk" | "removed-risk" | "new-protection" | "lost-protection" | "reworded-risk"
    new_clauses: list[Clause]


@dataclass
class Diff:
    old: Report
    new: Report
    changes: list[Change]

    @property
    def worse(self) -> list[Change]:
        return [c for c in self.changes if c.kind in ("new-risk", "lost-protection")]

    @property
    def better(self) -> list[Change]:
        return [c for c in self.changes if c.kind in ("removed-risk", "new-protection")]

    @property
    def reworded(self) -> list[Change]:
        """Same risk in both versions, but with new wording worth a human look."""
        return [c for c in self.changes if c.kind == "reworded-risk"]

    @property
    def delta(self) -> int:
        return self.new.score - self.old.score


def compare(old: Report, new: Report) -> Diff:
    before = {f.rule.id: f for f in old.findings}
    after = {f.rule.id: f for f in new.findings}
    old_text = {_norm(c.text) for f in old.findings for c in f.clauses}
    changes: list[Change] = []

    for rid, f in after.items():
        fresh = [c for c in f.clauses if _norm(c.text) not in old_text]
        good = f.rule.severity == GOOD
        if rid not in before:
            changes.append(Change(f, "new-protection" if good else "new-risk", fresh))
        elif fresh and not good:
            changes.append(Change(f, "reworded-risk", fresh))  # same risk, new wording
    for rid, f in before.items():
        if rid not in after:
            changes.append(Change(f, "lost-protection" if f.rule.severity == GOOD else "removed-risk", []))

    changes.sort(key=lambda c: (_GROUP[c.kind], _RANK[c.finding.rule.severity]))
    return Diff(old, new, changes)
