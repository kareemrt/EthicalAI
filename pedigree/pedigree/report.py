"""Turn audit results into things people read: terminal text, JSON, an
ATTRIBUTION file, a filtered "clean" manifest, and an SVG summary card."""

from __future__ import annotations

import csv
import json
import os
import sys
from html import escape

from .audit import Policy, Result, summarize

COLOR = {"pass": "32", "warn": "33", "block": "31", "dim": "2", "bold": "1"}
ICON = {"pass": "✓", "warn": "!", "block": "✗"}
BAR = {"pass": "█", "warn": "▓", "block": "░"}


def _paint(text: str, key: str, on: bool) -> str:
    return f"\033[{COLOR[key]}m{text}\033[0m" if on else text


def use_color(stream=sys.stdout) -> bool:
    return stream.isatty() and "NO_COLOR" not in os.environ


def text(results: list[Result], policy: Policy, verbose: bool = False, color: bool = False) -> str:
    s = summarize(results)
    p = lambda t, k: _paint(t, k, color)
    out = [p(f"Pedigree audit · use={policy.use} · ship={policy.ship} · {s['total']} records", "bold"), ""]

    for r in results:
        if r.verdict == "pass" and not verbose:
            continue
        out.append(f"  {p(ICON[r.verdict], r.verdict)} {r.record.id}  {p(r.license.id, 'dim')}")
        for f in r.findings:
            out.append(f"      {p(f.level.upper().ljust(5), f.level)} {f.code}: {f.message}")
    if len(out) > 2:
        out.append("")

    width = 40
    bar = "".join(p(BAR[k] * round(width * s[k] / max(s["total"], 1)), k) for k in ("pass", "warn", "block"))
    out.append(f"  {bar}")
    out.append("  " + "   ".join(p(f"{ICON[k]} {s[k]} {k}", k) for k in ("pass", "warn", "block")))
    if s["findings"]:
        out.append("  top issues: " + ", ".join(f"{c} ×{n}" for c, n in list(s["findings"].items())[:4]))
    return "\n".join(out)


def as_json(results: list[Result], policy: Policy) -> str:
    return json.dumps({
        "policy": {"use": policy.use, "ship": policy.ship},
        "summary": summarize(results),
        "records": [{
            "row": r.record.row, "id": r.record.id, "source": r.record.source,
            "license": r.license.id, "verdict": r.verdict,
            "findings": [vars(f) for f in r.findings],
        } for r in results],
    }, indent=2, ensure_ascii=False)


def attribution(results: list[Result]) -> str:
    """Markdown credits for every usable record whose license requires them."""
    lines = ["# Attribution", "",
             "This work uses the following material, credited as its licenses require.", ""]
    for r in results:
        if r.verdict != "block" and r.license.attribution:
            who = r.record.author or "Unknown author"
            src = f" — <{r.record.source}>" if r.record.source else ""
            lines.append(f"- **{r.record.id}** by {who}, licensed {r.license.id}{src}")
    return "\n".join(lines) + "\n"


def write_clean(results: list[Result], path: str, allow_warn: bool = True) -> int:
    """Write the original rows that survived the audit. Returns rows written."""
    keep = [r for r in results if r.verdict == "pass" or (allow_warn and r.verdict == "warn")]
    cols: list[str] = []
    for r in keep:
        cols += [c for c in r.record.raw if c not in cols]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols + ["pedigree_license", "pedigree_verdict"])
        w.writeheader()
        for r in keep:
            w.writerow({**r.record.raw, "pedigree_license": r.license.id, "pedigree_verdict": r.verdict})
    return len(keep)


def svg_card(results: list[Result], policy: Policy, title: str = "Dataset") -> str:
    """A small, self-contained SVG summary card for READMEs and dataset cards."""
    s = summarize(results)
    total = max(s["total"], 1)
    hue = {"pass": "#2f9e44", "warn": "#e8a317", "block": "#d6336c"}
    W, x, bars, legend = 520, 24, [], []
    for i, k in enumerate(("pass", "warn", "block")):
        w = (W - 48) * s[k] / total
        if w:
            bars.append(f'<rect x="{x:.1f}" y="84" width="{w:.1f}" height="18" fill="{hue[k]}"/>')
        x += w
        legend.append(f'<circle cx="{32 + i * 120}" cy="128" r="5" fill="{hue[k]}"/>'
                      f'<text x="{42 + i * 120}" y="132" class="t">{s[k]} {k}</text>')
    issues = " · ".join(f"{c} ×{n}" for c, n in list(s["findings"].items())[:3]) or "no issues"
    usable = round(100 * (s["pass"] + s["warn"]) / total)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="180" viewBox="0 0 {W} 180" role="img" aria-label="Pedigree audit: {usable}% usable">
<style>.t{{font:13px system-ui,sans-serif;fill:#495057}}.h{{font:600 17px system-ui,sans-serif;fill:#212529}}.n{{font:700 30px system-ui,sans-serif;fill:#212529}}</style>
<rect width="{W}" height="180" rx="12" fill="#f8f9fa" stroke="#dee2e6"/>
<text x="24" y="36" class="h">{escape(title)} · provenance audit</text>
<text x="24" y="58" class="t">{s['total']} records · use={policy.use} · ship={policy.ship}</text>
<text x="{W - 24}" y="52" class="n" text-anchor="end">{usable}%</text>
<text x="{W - 24}" y="70" class="t" text-anchor="end">usable</text>
<rect x="24" y="84" width="{W - 48}" height="18" rx="4" fill="#e9ecef"/>
{''.join(bars)}
{''.join(legend)}
<text x="24" y="160" class="t">{escape(issues)}</text>
</svg>
"""
