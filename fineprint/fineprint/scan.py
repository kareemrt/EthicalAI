"""Turn a policy document into clauses, run the rules, and score the result."""
from __future__ import annotations

import re
import sys
import urllib.request
from dataclasses import dataclass, field
from html.parser import HTMLParser

from .rules import GOOD, HIGH, LOW, MEDIUM, NEGATION, PENALTY, RULES, Rule

NEG_WINDOW = 50  # characters before a trigger in which a negation cancels it


# --- Loading ------------------------------------------------------------------
class _TextOnly(HTMLParser):
    """Minimal HTML → text: keeps block structure, drops scripts and styles."""

    BLOCK = {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6", "tr", "section", "article"}
    SKIP = {"script", "style", "noscript", "head", "svg"}

    def __init__(self):
        super().__init__()
        self.out, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        self._skip += tag in self.SKIP
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_endtag(self, tag):
        self._skip -= tag in self.SKIP and self._skip > 0
        if tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.out.append(data)


def html_to_text(html: str) -> str:
    parser = _TextOnly()
    parser.feed(html)
    return re.sub(r"[ \t]+", " ", "".join(parser.out))


def load(source: str) -> str:
    """Read a policy from a path, an http(s) URL, or '-' for stdin."""
    if source == "-":
        text = sys.stdin.read()
    elif re.match(r"https?://", source):
        req = urllib.request.Request(source, headers={"User-Agent": "fineprint/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            text = resp.read().decode(resp.headers.get_content_charset() or "utf-8", "replace")
    else:
        with open(source, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    return html_to_text(text) if re.search(r"<(?:html|body|p|div)\b", text, re.I) else text


# --- Clauses ------------------------------------------------------------------
@dataclass(frozen=True)
class Clause:
    line: int
    text: str


_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+(?=[A-Z\"'(\[])")
_BULLET = re.compile(r"^\s*(?:[-*•]+|\d+[.)]|\([a-z0-9]+\)|#+)\s*")


def _is_heading(raw: str, line: str) -> bool:
    """Short, unpunctuated, and marked or capitalised like a title."""
    words = line.split()
    if len(words) > 8 or re.search(r"[.!?;,]", line):
        return False
    return bool(re.match(r"\s*(?:#|\d+[.)])", raw)) or line.isupper() or all(w[0].isupper() for w in words if len(w) > 3)


def clauses(text: str) -> list[Clause]:
    """Split text into sentence-sized clauses, remembering each one's source line.

    Wrapped paragraphs are joined first; short unpunctuated lines are treated
    as headings so they don't bleed into the sentence that follows.
    """
    out: list[Clause] = []
    buf: list[tuple[int, str]] = []  # (line number, text) for the current paragraph

    def flush():
        if not buf:
            return
        para, starts = "", []
        for n, line in buf:
            starts.append((len(para), n))
            para += line + " "
        pos = 0
        for sent in _SENTENCE_END.split(para.strip()):
            pos = para.index(sent, pos)
            line_no = max(n for off, n in starts if off <= pos)
            if len(sent.split()) >= 3:  # skip fragments
                out.append(Clause(line_no, sent.strip()))
            pos += len(sent)
        buf.clear()

    for n, raw in enumerate(text.splitlines(), 1):
        line = _BULLET.sub("", raw).strip()
        if not line or _BULLET.match(raw):
            flush()
        if line:
            buf.append((n, line))
            if len(buf) == 1 and _is_heading(raw, line):
                flush()
    flush()
    return out


# --- Matching -----------------------------------------------------------------
@dataclass
class Finding:
    rule: Rule
    clauses: list[Clause] = field(default_factory=list)


def _negated(sentence: str, at: int) -> bool:
    return bool(NEGATION.search(sentence[max(0, at - NEG_WINDOW):at]))


def matches(rule: Rule, sentence: str) -> bool:
    if rule.context and not rule.context.search(sentence):
        return False
    for m in rule.trigger.finditer(sentence):
        if not (rule.negatable and _negated(sentence, m.start())):
            return True
    return False


@dataclass
class Report:
    source: str
    findings: list[Finding]
    n_clauses: int

    @property
    def score(self) -> int:
        """0 (worst) – 100 (best). Each rule counts once, so long documents aren't punished for length."""
        return max(0, min(100, 100 - sum(PENALTY[f.rule.severity] for f in self.findings)))

    @property
    def grade(self) -> str:
        s = self.score
        if self.by_severity(HIGH):
            s = min(s, 74)  # any high-severity risk caps the grade at C
        return "A" if s >= 90 else "B" if s >= 75 else "C" if s >= 60 else "D" if s >= 40 else "F"

    def by_severity(self, severity: str) -> list[Finding]:
        return [f for f in self.findings if f.rule.severity == severity]

    @property
    def risks(self) -> list[Finding]:
        return [f for s in (HIGH, MEDIUM, LOW) for f in self.by_severity(s)]

    @property
    def protections(self) -> list[Finding]:
        return self.by_severity(GOOD)


def scan(text: str, source: str = "<text>", rules=RULES) -> Report:
    found: dict[str, Finding] = {}
    cl = clauses(text)
    for c in cl:
        for rule in rules:
            if matches(rule, c.text):
                found.setdefault(rule.id, Finding(rule)).clauses.append(c)
    order = {r.id: i for i, r in enumerate(rules)}
    return Report(source, sorted(found.values(), key=lambda f: order[f.rule.id]), len(cl))


__all__ = ["Clause", "Finding", "Report", "clauses", "load", "matches", "scan", "HIGH", "MEDIUM", "LOW", "GOOD"]
