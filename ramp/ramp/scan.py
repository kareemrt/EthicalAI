"""Load pages (files, folders or URLs), run the rules, and score the result."""
from __future__ import annotations

import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .dom import parse
from .rules import Finding, run

HTML_EXT = {".html", ".htm", ".xhtml"}


@dataclass
class PageResult:
    source: str
    findings: list[Finding] = field(default_factory=list)
    error: str = ""

    @property
    def errors(self) -> int:
        return sum(f.severity == "error" for f in self.findings)

    @property
    def warnings(self) -> int:
        return sum(f.severity == "warning" for f in self.findings)

    @property
    def score(self) -> int:
        """0-100. Each distinct failing rule costs more than repeats of it,
        so one broken template doesn't drown out everything else."""
        penalty = 0.0
        for rid in {f.rule for f in self.findings}:
            hits = [f for f in self.findings if f.rule == rid]
            base = 12 if hits[0].severity == "error" else 5
            penalty += base + min(len(hits) - 1, 8) * base / 4
        return max(0, round(100 - penalty))


def fetch(url: str, timeout: float = 15) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "ramp-a11y-audit/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        return r.read(5_000_000).decode(charset, "replace")


def expand(targets: list[str]) -> list[str]:
    out: list[str] = []
    for t in targets:
        p = Path(t)
        if t.startswith(("http://", "https://")) or p.is_file():
            out.append(t)
        elif p.is_dir():
            out.extend(sorted(str(f) for f in p.rglob("*") if f.suffix.lower() in HTML_EXT))
        else:
            out.append(t)  # let scan_one report it
    return out


def scan_html(html: str, source: str = "<string>", **kw) -> PageResult:
    findings = run(parse(html), **kw)
    for f in findings:
        f.file = source
    return PageResult(source, findings)


def scan_one(target: str, **kw) -> PageResult:
    try:
        if target.startswith(("http://", "https://")):
            html = fetch(target)
        else:
            html = Path(target).read_text(encoding="utf-8", errors="replace")
    except Exception as e:  # network, permissions, missing file
        return PageResult(target, error=f"{type(e).__name__}: {e}")
    return scan_html(html, target, **kw)


def scan(targets: list[str], **kw) -> list[PageResult]:
    return [scan_one(t, **kw) for t in expand(targets)]
