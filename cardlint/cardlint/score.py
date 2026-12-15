"""Run the rubric against a parsed card and grade it."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .parse import COMMENT, Card, Section, clean, words
from .rubric import PLACEHOLDER, RUBRIC, Check

CREDIT = {"pass": 1.0, "weak": 0.5, "empty": 0.0, "missing": 0.0, "fail": 0.0}
GRADES = ((90, "A"), (75, "B"), (60, "C"), (40, "D"), (0, "F"))
EMPTY_FIELD = re.compile(r"(?m)^\s*[-*]?\s*\*\*[^*\n]+\*\*:?\s*$")


@dataclass
class Result:
    check: Check
    status: str          # pass | weak | empty | missing | fail
    detail: str
    line: int | None = None

    @property
    def earned(self) -> float:
        return CREDIT[self.status] * self.check.weight


@dataclass
class Report:
    card: Card
    results: list

    @property
    def score(self) -> int:
        total = sum(r.check.weight for r in self.results)
        return round(100 * sum(r.earned for r in self.results) / total)

    @property
    def grade(self) -> str:
        return next(g for floor, g in GRADES if self.score >= floor)

    def fixes(self, limit: int = 5) -> list:
        """Most valuable fixes first: the most points left on the table."""
        open_ = [r for r in self.results if r.status != "pass"]
        return sorted(open_, key=lambda r: r.check.weight - r.earned, reverse=True)[:limit]


def lint(card: Card, rubric=RUBRIC) -> Report:
    return Report(card, [_evaluate(card, c) for c in rubric])


def _evaluate(card: Card, check: Check) -> Result:
    body = _blank_comments(card.text)
    if check.negative:
        hits = [(_line(body, m.start()), m.group(0)) for m in re.finditer(check.mentions, body, re.I)]
        if not hits:
            return Result(check, "pass", "no absolute claims found")
        quoted = ", ".join(f'"{h}" (L{n})' for n, h in hits[:3])
        return Result(check, "fail", f"absolute claim: {quoted}", hits[0][0])

    sections = [s for s in card.sections if s.level and re.search(check.headings, s.title, re.I)]
    if sections:
        judged = [_judge(s, check) for s in sections]
        return max(judged, key=lambda r: CREDIT[r.status])

    if check.meta_keys and any(card.meta.get(k) for k in check.meta_keys):
        key = next(k for k in check.meta_keys if card.meta.get(k))
        if check.id == "license":
            return Result(check, "pass", f"front matter `license: {card.meta[key]}`")
        return Result(check, "weak", f"only front-matter `{key}`; no prose section explains it")

    m = check.mentions and re.search(check.mentions, body, re.I)
    if m:
        return Result(check, "weak", f'mentioned in passing ("{m.group(0)}") but no dedicated section',
                      _line(body, m.start()))
    return Result(check, "missing", "no section found")


def _judge(s: Section, check: Check) -> Result:
    text = clean(s.content)
    filler = [m.group(0) for m in re.finditer(PLACEHOLDER, text, re.I)]
    real = re.sub(PLACEHOLDER, " ", text, flags=re.I)
    real = EMPTY_FIELD.sub("", real)  # "- **Hours used:** [TBD]" is a label, not content
    n = words(real)
    where = f'"{s.title}"'

    if n == 0 or (filler and n < max(1, check.min_words // 3)):
        why = ("section is empty" if not filler else
               f"only template filler ({filler[0]})" if n == 0 else
               f"{n} words plus template filler ({filler[0]})")
        return Result(check, "empty", f"{where}: {why}", s.line)
    if n < check.min_words:
        return Result(check, "weak", f"{where}: only {n} words (aim for {check.min_words}+)", s.line)
    if check.evidence and not re.search(check.evidence, real, re.I):
        return Result(check, "weak", f"{where}: no {check.evidence_label}", s.line)
    note = f" ({len(filler)} placeholder(s) left inside)" if filler else ""
    return Result(check, "pass", f"{where}: {n} words{note}", s.line)


def _blank_comments(text: str) -> str:
    """Remove HTML comments but keep line numbers stable."""
    return COMMENT.sub(lambda m: "\n" * m.group(0).count("\n"), text)


def _line(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1
