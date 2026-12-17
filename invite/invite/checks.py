"""The engine: run every rule over a job ad and score the result."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import rules as R

WEIGHT = {"high": 15, "medium": 7, "low": 3, "info": 0}
SEVERITIES = ("high", "medium", "low", "info")
_WORD = re.compile(r"[A-Za-z][A-Za-z'-]*")
_SENTENCE = re.compile(r"[.!?]+|\n+")


@dataclass
class Finding:
    rule: str
    category: str
    severity: str
    why: str
    suggest: str
    line: int = 0          # 1-based; 0 = whole document
    start: int = 0         # column span within the line
    end: int = 0
    text: str = ""
    replace: str | None = None
    source: str = ""


@dataclass
class Report:
    name: str
    text: str
    findings: list[Finding] = field(default_factory=list)
    masculine: list[str] = field(default_factory=list)
    feminine: list[str] = field(default_factory=list)
    words: int = 0
    reading_ease: float = 0.0

    @property
    def issues(self) -> list[Finding]:
        return [f for f in self.findings if f.severity != "info"]

    @property
    def score(self) -> int:
        counts: dict[str, int] = {}
        for f in self.issues:
            counts[f.rule] = counts.get(f.rule, 0) + 1
        sev = {f.rule: f.severity for f in self.issues}
        # Repeats of one rule count, but at a discount: max 2x the first hit.
        penalty = sum(WEIGHT[sev[r]] * (1 + 0.5 * (min(n, 3) - 1)) for r, n in counts.items())
        return max(0, round(100 - penalty))

    @property
    def grade(self) -> str:
        return "Inviting" if self.score >= 85 else "Needs polish" if self.score >= 65 else "Needs work"

    @property
    def coding(self) -> str:
        m, f = len(self.masculine), len(self.feminine)
        return "masculine-coded" if m > f else "feminine-coded" if f > m else "neutral"


def strip_markup(text: str) -> str:
    """Crude HTML → text so pasted postings work too."""
    text = re.sub(r"(?is)<(script|style).*?</\1>", "", text)
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d)>", "\n", text)
    text = re.sub(r"(?i)<li[^>]*>", "- ", text)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"&nbsp;", " ", re.sub(r"&amp;", "&", text))


def _overlaps(taken: list[tuple[int, int]], s: int, e: int) -> bool:
    return any(s < te and ts < e for ts, te in taken)


def _replacement(rule: R.Rule, matched: str) -> str | None:
    if isinstance(rule.replace, dict):
        rep = rule.replace.get(matched.lower())
    else:
        rep = rule.replace
    if rep and matched[:1].isupper():
        rep = rep[0].upper() + rep[1:]
    return rep


def _phrase_findings(lines: list[str]) -> list[Finding]:
    out = []
    for no, line in enumerate(lines, 1):
        taken: list[tuple[int, int]] = []
        for rule in R.RULES:
            for m in rule.pattern.finditer(line):
                if _overlaps(taken, *m.span()):
                    continue
                taken.append(m.span())
                out.append(Finding(rule.id, rule.category, rule.severity, rule.why, rule.suggest,
                                   no, m.start(), m.end(), m.group(), _replacement(rule, m.group()),
                                   rule.source))
    return out


def _stem(word: str, stems: list[str]) -> str | None:
    w = word.lower()
    return next((s for s in stems if w.startswith(s)), None)


def alternative(word: str) -> str | None:
    """A gentler synonym for a masculine-coded word, if we have one."""
    stem = _stem(word, R.MASCULINE)
    return R.ALTERNATIVES.get(stem) if stem else None


def _coded_words(lines: list[str], report: Report) -> list[Finding]:
    out = []
    for no, line in enumerate(lines, 1):
        for m in _WORD.finditer(line):
            if stem := _stem(m.group(), R.MASCULINE):
                report.masculine.append(m.group().lower())
                alt = R.ALTERNATIVES.get(stem)
                out.append(Finding("coded.masculine", "gender-coded", "info",
                                   "Masculine-coded word (Gaucher et al. 2011).",
                                   f"Consider '{alt}'." if alt else "Balance with communal wording.",
                                   no, m.start(), m.end(), m.group(), source="gaucher"))
            elif _stem(m.group(), R.FEMININE):
                report.feminine.append(m.group().lower())
    if len(report.masculine) > len(report.feminine):
        out.append(Finding(
            "coded.balance", "gender-coded", "medium",
            f"Masculine-coded overall ({len(report.masculine)} masculine vs "
            f"{len(report.feminine)} feminine-coded words). In controlled studies this wording "
            "made jobs less appealing to women and lowered their sense of belonging.",
            "Swap a few masculine-coded words, and describe collaboration and support.",
            source="gaucher"))
    return out


def _first_line(lines: list[str], pattern: re.Pattern) -> int:
    return next((i for i, l in enumerate(lines, 1) if pattern.search(l)), 0)


def _structure(lines: list[str], text: str) -> list[Finding]:
    out = []
    if not R.PAY_RANGE.search(text):
        out.append(Finding("pay.missing", "pay", "high",
                           "No pay range. Ranges are legally required in a growing list of places, "
                           "and secrecy widens gender and racial pay gaps.",
                           "Post the real range, e.g. '$72,000–$88,000 per year'.",
                           _first_line(lines, R.PAY_VAGUE), source="pay"))
    if not R.EEO.search(text):
        out.append(Finding("inclusion.eeo", "inclusion", "low",
                           "No equal-opportunity statement.",
                           "Add: 'We welcome applicants of every background and identity.'"))
    if not R.ACCOMMODATION.search(text):
        out.append(Finding("inclusion.accommodation", "inclusion", "low",
                           "Doesn't say how to ask for accommodations during hiring.",
                           "Add: 'Need an adjustment to apply or interview? Email jobs@… and we'll make it.'",
                           source="ada"))
    for no, line in enumerate(lines, 1):
        if R.DEGREE.search(line) and R.DEGREE_REQUIRED.search(line) and not R.DEGREE_FLEX.search(line):
            out.append(Finding("requirements.degree", "requirements", "medium",
                               "A hard degree requirement screens out skilled people from other paths.",
                               "Add 'or equivalent practical experience'.", no, source="skills"))
    out.extend(_requirement_overload(lines))
    return out


def _requirement_overload(lines: list[str]) -> list[Finding]:
    out = []
    for i, line in enumerate(lines):
        if not R.REQ_HEADING.match(line):
            continue
        n = 0
        for nxt in lines[i + 1:]:
            if R.BULLET.match(nxt):
                n += 1
            elif nxt.strip():
                break
        if n > R.MAX_REQUIREMENTS:
            out.append(Finding("requirements.overload", "requirements", "medium",
                               f"{n} requirements. Long must-have lists deter qualified people "
                               "who don't tick every box — disproportionately women.",
                               f"Keep {R.MAX_REQUIREMENTS} or fewer true must-haves; move the rest to 'nice to have'.",
                               i + 1))
    return out


def _syllables(word: str) -> int:
    w = word.lower().strip("'")
    n = len(re.findall(r"[aeiouy]+", w))
    if w.endswith("e") and not w.endswith(("le", "ee")) and n > 1:
        n -= 1
    return max(1, n)


def reading_ease(text: str) -> tuple[int, float]:
    """Word count and Flesch reading ease (higher = easier; 60+ is plain English)."""
    words = _WORD.findall(text)
    sentences = max(1, len([s for s in _SENTENCE.split(text) if _WORD.search(s)]))
    if not words:
        return 0, 0.0
    syl = sum(map(_syllables, words))
    return len(words), round(206.835 - 1.015 * len(words) / sentences - 84.6 * syl / len(words), 1)


def analyze(text: str, name: str = "job ad") -> Report:
    if re.search(r"<(p|div|li|br|h\d)\b", text, re.I):
        text = strip_markup(text)
    lines = text.splitlines()
    report = Report(name, text)
    report.words, report.reading_ease = reading_ease(text)
    report.findings = _phrase_findings(lines) + _coded_words(lines, report) + _structure(lines, text)
    if report.reading_ease < 30:
        report.findings.append(Finding("clarity.reading-ease", "clarity", "low",
                                       f"Hard to read (Flesch {report.reading_ease}). Dense ads lose "
                                       "applicants, especially non-native readers.",
                                       "Shorter sentences, everyday words, one idea per bullet."))
    if report.words > 700:
        report.findings.append(Finding("clarity.length", "clarity", "low",
                                       f"{report.words} words — most strong ads are 300–650.",
                                       "Cut boilerplate; keep the role, the must-haves, pay and how to apply."))
    report.findings.sort(key=lambda f: (SEVERITIES.index(f.severity), f.line, f.start))
    return report


def _article(before: str, word: str) -> str:
    """Keep 'a'/'an' grammatical when the word after it changes ('a rockstar' → 'an expert')."""
    m = re.search(r"\b(a|an) $", before, re.I)
    if not m:
        return before
    art = "an" if word[:1].lower() in "aeiou" else "a"
    art = art.capitalize() if m.group(1)[0].isupper() else art
    return before[:m.start()] + art + " "


def fix(report: Report) -> str:
    """Apply every safe, automatic replacement. Everything else needs a human."""
    lines = report.text.splitlines()
    edits = sorted((f for f in report.findings if f.replace), key=lambda f: (f.line, -f.start))
    for f in edits:
        line = lines[f.line - 1]
        lines[f.line - 1] = _article(line[:f.start], f.replace) + f.replace + line[f.end:]
    return "\n".join(lines) + ("\n" if report.text.endswith("\n") else "")
