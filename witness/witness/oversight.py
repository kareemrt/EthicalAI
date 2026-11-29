"""Is the human in the loop actually looking?

Reads the decision log and measures, per model, how much real human
oversight happened. Convention for entry `data` fields (all optional):

    model           which system made the call            "credit-v3"
    decision        what the model decided                "deny"
    reviewer        who reviewed it (absent = nobody)      "ana"
    review_seconds  how long the review took               48
    overridden      did the human change the outcome?      true / false

The headline risk is *automation bias*: reviews that exist on paper but
take seconds and never disagree with the model. That is a rubber stamp,
not oversight.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from statistics import median

# Thresholds — deliberately simple and visible so they can be argued with.
MIN_REVIEWS = 20          # don't judge a reviewer pool on a handful of cases
RUBBER_STAMP_SECONDS = 10  # median review faster than this…
RUBBER_STAMP_OVERRIDE = 0.01  # …and overrides rarer than 1 in 100
DEFAULT_ADVERSE = ("deny", "reject", "decline", "flag", "terminate", "remove")


@dataclass
class ModelStats:
    model: str
    decisions: int = 0
    reviewed: int = 0
    overridden: int = 0
    adverse: int = 0
    adverse_unreviewed: int = 0
    review_times: list[float] = field(default_factory=list, repr=False)
    reviewers: set[str] = field(default_factory=set, repr=False)
    flags: list[str] = field(default_factory=list)

    @property
    def coverage(self) -> float:
        return self.reviewed / self.decisions if self.decisions else 0.0

    @property
    def override_rate(self) -> float:
        return self.overridden / self.reviewed if self.reviewed else 0.0

    @property
    def median_review(self) -> float | None:
        return median(self.review_times) if self.review_times else None

    def as_dict(self) -> dict:
        d = asdict(self)
        d.pop("review_times")
        d["reviewers"] = sorted(self.reviewers)
        d.update(coverage=round(self.coverage, 4),
                 override_rate=round(self.override_rate, 4),
                 median_review_seconds=self.median_review)
        return d


def analyze(entries: Iterable[dict], adverse: Iterable[str] = DEFAULT_ADVERSE) -> list[ModelStats]:
    adverse = {a.lower() for a in adverse}
    stats: dict[str, ModelStats] = defaultdict(lambda: ModelStats(""))

    for entry in entries:
        data = entry.get("data", {}) if isinstance(entry, dict) else {}
        model = str(data.get("model", "(unspecified)"))
        s = stats[model]
        s.model = model
        s.decisions += 1

        reviewed = bool(data.get("reviewer"))
        is_adverse = str(data.get("decision", "")).lower() in adverse
        if reviewed:
            s.reviewed += 1
            s.reviewers.add(str(data["reviewer"]))
            s.overridden += bool(data.get("overridden"))
            if isinstance(data.get("review_seconds"), (int, float)):
                s.review_times.append(float(data["review_seconds"]))
        if is_adverse:
            s.adverse += 1
            s.adverse_unreviewed += not reviewed

    for s in stats.values():
        s.flags = _flags(s)
    return sorted(stats.values(), key=lambda s: (-len(s.flags), s.model))


def _flags(s: ModelStats) -> list[str]:
    flags = []
    med = s.median_review
    if (s.reviewed >= MIN_REVIEWS and med is not None and med < RUBBER_STAMP_SECONDS
            and s.override_rate < RUBBER_STAMP_OVERRIDE):
        flags.append(f"rubber-stamp risk: median review {med:.0f}s, "
                     f"{s.overridden} override(s) in {s.reviewed} reviews")
    if s.adverse_unreviewed:
        flags.append(f"{s.adverse_unreviewed} adverse decision(s) with no human review")
    if s.reviewed and len(s.reviewers) == 1 and s.reviewed >= MIN_REVIEWS:
        flags.append("single reviewer: one person reviewed every case")
    return flags
