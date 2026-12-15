"""Present a Report as terminal text, Markdown, JSON or an SVG scorecard."""
from __future__ import annotations

import json
import math
from xml.sax.saxutils import escape

from .score import Report

ICON = {"pass": "✓", "weak": "~", "empty": "○", "missing": "✗", "fail": "!"}
EMOJI = {"pass": "✅", "weak": "🟡", "empty": "⭕", "missing": "❌", "fail": "⛔"}
ANSI = {"pass": "32", "weak": "33", "empty": "31", "missing": "31", "fail": "31"}
HEX = {"pass": "#0aac23", "weak": "#fbb315", "empty": "#dc3c3d", "missing": "#dc3c3d", "fail": "#dc3c3d"}


def bar(score: int, width: int = 20) -> str:
    filled = round(score / 100 * width)
    return "█" * filled + "░" * (width - filled)


def text(report: Report, color: bool = False) -> str:
    paint = (lambda s, c: f"\033[{c}m{s}\033[0m") if color else (lambda s, c: s)
    out = [paint(f"cardlint · {report.card.source}", "1"),
           f"Score {report.score}/100  Grade {report.grade}  {bar(report.score)}", ""]
    for r in report.results:
        tag = paint(f"{ICON[r.status]} {r.status:<7}", ANSI[r.status])
        line = f"L{r.line}" if r.line else ""
        out.append(f"  {tag}  {r.check.title:<34} {line:>5}  {r.detail}")
    fixes = report.fixes()
    if fixes:
        out += ["", paint("Top fixes", "1")]
        out += [f"  {i}. {r.check.title}: {r.check.fix}" for i, r in enumerate(fixes, 1)]
    return "\n".join(out)


def summary(reports: list) -> str:
    rows = [f"{r.score:>5}  {r.grade:^5}  {bar(r.score, 10)}  {r.card.source}" for r in reports]
    avg = round(sum(r.score for r in reports) / len(reports)) if reports else 0
    return "\n".join(["Score  Grade  Bar         Card", *rows, f"\n{len(reports)} card(s), mean score {avg}"])


def markdown(report: Report) -> str:
    out = [f"## cardlint report: `{report.card.source}`", "",
           f"**Score {report.score}/100 · Grade {report.grade}**", "",
           "| | Check | Weight | Finding |", "|---|---|---:|---|"]
    for r in report.results:
        loc = f" (L{r.line})" if r.line else ""
        out.append(f"| {EMOJI[r.status]} | {r.check.title} | {r.check.weight} | {r.detail}{loc} |")
    fixes = report.fixes()
    if fixes:
        out += ["", "### Top fixes", ""]
        out += [f"{i}. **{r.check.title}**: {r.check.fix} *Why: {r.check.why}* ({'; '.join(r.check.refs)})"
                for i, r in enumerate(fixes, 1)]
    return "\n".join(out) + "\n"


def to_json(reports: list) -> str:
    return json.dumps([{
        "source": rep.card.source, "score": rep.score, "grade": rep.grade,
        "results": [{"id": r.check.id, "title": r.check.title, "status": r.status,
                     "weight": r.check.weight, "earned": r.earned, "detail": r.detail,
                     "line": r.line, "fix": r.check.fix, "refs": list(r.check.refs)}
                    for r in rep.results],
    } for rep in reports], indent=2, ensure_ascii=False)


def svg(report: Report) -> str:
    """A self-contained scorecard image, readable on light and dark pages."""
    rows, top, step, w = report.results, 132, 26, 600
    h = top + step * len(rows) + 16
    ring = 2 * math.pi * 40
    colour = HEX["pass"] if report.score >= 75 else HEX["weak"] if report.score >= 40 else HEX["fail"]
    counts = {s: sum(r.status == s for r in rows) for s in ("pass", "weak")}
    open_ = len(rows) - counts["pass"] - counts["weak"]
    name = escape(report.card.source.split("/")[-1] or "model card")

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" role="img" '
           f'aria-label="cardlint score {report.score} of 100, grade {report.grade}">',
           f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="#ffffff" stroke="#d0d7de"/>',
           '<circle cx="64" cy="62" r="40" fill="none" stroke="#eaeef2" stroke-width="9"/>',
           f'<circle cx="64" cy="62" r="40" fill="none" stroke="{colour}" stroke-width="9" stroke-linecap="round" '
           f'stroke-dasharray="{ring * report.score / 100:.1f} {ring:.1f}" transform="rotate(-90 64 62)"/>',
           f'<text x="64" y="70" text-anchor="middle" font-size="26" font-weight="700" fill="#1f2328">{report.score}</text>',
           f'<text x="124" y="48" font-size="20" font-weight="700" fill="#1f2328">Grade {report.grade}</text>',
           f'<text x="124" y="72" font-size="14" fill="#656d76">{name}</text>',
           f'<text x="124" y="94" font-size="13" fill="#656d76">{counts["pass"]} pass · {counts["weak"]} weak · '
           f'{open_} open · {len(rows)} checks</text>',
           f'<line x1="20" y1="{top - 18}" x2="{w - 20}" y2="{top - 18}" stroke="#eaeef2"/>']
    for i, r in enumerate(rows):
        y = top + i * step
        out += [f'<circle cx="30" cy="{y - 4}" r="5" fill="{HEX[r.status]}"/>',
                f'<text x="44" y="{y}" font-size="13" fill="#1f2328">{escape(r.check.title)}</text>',
                f'<text x="330" y="{y}" font-size="12" font-weight="600" fill="#656d76">{r.status.upper()}</text>',
                # track length = the check's weight; fill = points earned
                f'<rect x="410" y="{y - 9}" width="{170 * r.check.weight / 12:.1f}" height="6" rx="3" fill="#eaeef2"/>',
                f'<rect x="410" y="{y - 9}" width="{170 * r.earned / 12:.1f}" height="6" rx="3" fill="{HEX[r.status]}"/>']
    out.append("</svg>")
    return "\n".join(out) + "\n"
