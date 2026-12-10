"""Render a Report as terminal text, Markdown, or JSON."""

import json
import os
import sys
from dataclasses import asdict

from .inflation import Inflation
from .scan import Report

ORDER = ("clean", "partial", "contaminated", "skipped")
COLORS = {"clean": "32", "partial": "33", "contaminated": "31", "skipped": "90"}


def _c(text, code, on):
    return f"\033[{code}m{text}\033[0m" if on else text


def _bar(frac, width=20):
    full = round(frac * width)
    return "█" * full + "░" * (width - full)


def _clip(s, n=48):
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def text(rep: Report, bench: str, infl: Inflation | None = None, top: int = 10, color=None) -> str:
    on = sys.stdout.isatty() and not os.environ.get("NO_COLOR") if color is None else color
    total = len(rep.findings) or 1
    out = [
        _c("cleanroom · benchmark contamination report", "1", on),
        f"benchmark  {bench}  ({len(rep.findings)} items, {rep.n}-grams)",
        f"corpus     {rep.files} files · {rep.tokens:,} tokens · {rep.seconds:.2f}s",
        "",
    ]
    for v in ORDER:
        k = rep.counts.get(v, 0)
        if v == "skipped" and not k:
            continue
        out.append(f"  {_c(f'{v:<13}', COLORS[v], on)} {k:>5}  {_bar(k / total)}  {k / total:>4.0%}")

    exposed = sorted((f for f in rep.findings if f.overlap > 0), key=lambda f: -f.overlap)[:top]
    if exposed:
        out += ["", _c("Most-exposed items", "1", on)]
        w = max(len(f.id) for f in exposed)
        for f in exposed:
            out.append(f"  {f.id:<{w}}  {f.overlap:>4.0%}  {_c(f'{f.verdict:<12}', COLORS[f.verdict], on)}"
                       f"  {f.where}\n  {'':<{w}}        \"{_clip(f.text)}\"")

    if infl:
        out += ["", _c("Score inflation", "1", on)]
        for g in infl.groups:
            if g.n:
                out.append(f"  {g.name:<13} {g.mean:>6.1%} ± {g.ci:.1%}  (n={g.n})")
        if infl.gap is not None:
            sign = "higher" if infl.gap >= 0 else "lower"
            out.append(_c(f"  → the model scores {abs(infl.gap):.1f} pts {sign} on leaked items "
                          f"than on clean ones.", "31" if infl.gap > 5 else "0", on))
        if infl.missing:
            out.append(f"  ({infl.missing} items had no score and were left out)")
    return "\n".join(out)


def markdown(rep: Report, bench: str, infl: Inflation | None = None, top: int = 10) -> str:
    total = len(rep.findings) or 1
    out = [f"## Contamination report: `{bench}`", "",
           f"{len(rep.findings)} items · {rep.n}-gram matching · corpus of {rep.files} files, {rep.tokens:,} tokens", "",
           "| Verdict | Items | Share |", "|---|---:|---:|"]
    out += [f"| {v} | {rep.counts.get(v, 0)} | {rep.counts.get(v, 0) / total:.0%} |" for v in ORDER]
    exposed = sorted((f for f in rep.findings if f.overlap > 0), key=lambda f: -f.overlap)[:top]
    if exposed:
        out += ["", "| Item | Overlap | Verdict | First seen |", "|---|---:|---|---|"]
        out += [f"| {f.id} | {f.overlap:.0%} | {f.verdict} | `{f.where}` |" for f in exposed]
    if infl and infl.gap is not None:
        out += ["", "| Group | Score | n |", "|---|---:|---:|"]
        out += [f"| {g.name} | {g.mean:.1%} ± {g.ci:.1%} | {g.n} |" for g in infl.groups if g.n]
        out += ["", f"**Inflation gap:** {infl.gap:+.1f} points on contaminated vs. clean items."]
    return "\n".join(out)


def as_json(rep: Report, bench: str, infl: Inflation | None = None) -> str:
    d = {"benchmark": bench, **asdict(rep)}
    if infl:
        d["inflation"] = asdict(infl)
    return json.dumps(d, indent=2, default=str)
