"""Render a Report as terminal text, Markdown, JSON or a self-contained HTML page."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from html import escape

from .checks import Report, alternative
from .rules import SOURCES

_ANSI = {"high": "31", "medium": "33", "low": "36", "info": "2", "bold": "1", "dim": "2", "ok": "32"}


def _paint(on: bool):
    return (lambda s, c: f"\033[{_ANSI[c]}m{s}\033[0m") if on else (lambda s, c: s)


def _where(f) -> str:
    return f"L{f.line}" if f.line else "doc"


def text(r: Report, color: bool | None = None) -> str:
    if color is None:
        color = sys.stdout.isatty() and "NO_COLOR" not in os.environ
    c = _paint(color)
    filled = r.score // 5
    tone = "ok" if r.score >= 85 else "medium" if r.score >= 65 else "high"
    out = [
        c(f"invite · {r.name}", "bold"),
        f"Score {c(f'{r.score}/100', tone)}  {c('█' * filled, tone)}{c('░' * (20 - filled), 'dim')}  {r.grade}",
        c(f"{r.words} words · reading ease {r.reading_ease} · {r.coding} "
          f"({len(r.masculine)} masc / {len(r.feminine)} fem)", "dim"),
        "",
    ]
    if r.masculine:
        words = ", ".join(w + (f" → {alt}" if (alt := alternative(w)) else "")
                          for w in dict.fromkeys(r.masculine))
        out += [c("Masculine-coded: ", "info") + words, ""]
    for f in r.issues:
        quote = f' "{f.text}"' if f.text else ""
        fixed = c(f" → {f.replace}", "ok") if f.replace else ""
        out.append(f"{c(f.severity.upper().ljust(6), f.severity)} {f.category:<12} {_where(f):>5}{quote}{fixed}")
        out.append(c(f"       {f.why} {f.suggest}", "dim"))
    if not r.issues:
        out.append(c("No issues found. This ad reads as open to everyone.", "ok"))
    auto = sum(1 for f in r.issues if f.replace)
    if auto:
        out += ["", c(f"{auto} issue(s) can be fixed automatically: invite --fix {r.name}", "dim")]
    return "\n".join(out)


def markdown(r: Report) -> str:
    rows = "\n".join(
        f"| {f.severity} | {f.category} | {_where(f)} | {('`' + f.text + '`') if f.text else ''} "
        f"| {f.why} {f.suggest}{(' **Fix:** ' + f.replace) if f.replace else ''} |"
        for f in r.issues
    ) or "| – | – | – | – | No issues found |"
    return (
        f"## invite · {r.name}\n\n"
        f"**Score {r.score}/100 — {r.grade}** · {r.words} words · reading ease {r.reading_ease} · "
        f"{r.coding} ({len(r.masculine)} masculine / {len(r.feminine)} feminine-coded)\n\n"
        f"| Severity | Category | Where | Text | Why & what instead |\n|---|---|---|---|---|\n{rows}\n"
    )


def to_json(reports: list[Report]) -> str:
    return json.dumps([
        {"name": r.name, "score": r.score, "grade": r.grade, "words": r.words,
         "reading_ease": r.reading_ease, "coding": r.coding,
         "masculine": r.masculine, "feminine": r.feminine,
         "findings": [asdict(f) for f in r.findings]}
        for r in reports], indent=2)


# ── HTML ──────────────────────────────────────────────────────────────────

_CSS = """
:root{--bg:#f7f6f3;--card:#fff;--ink:#1c1c1e;--mute:#6b6b70;--line:#e4e2dc;
--high:#c2410c;--high-bg:#fde5d6;--medium:#a16207;--medium-bg:#fbefc4;--low:#0e7490;--low-bg:#d5eff4;
--info:#7c3aed;--info-bg:#ede4fd;--ok:#15803d}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#141416;--card:#1d1d20;--ink:#ececef;
--mute:#9a9aa2;--line:#2e2e33;--high:#fb923c;--high-bg:#4a2412;--medium:#facc15;--medium-bg:#3f3410;
--low:#5ed3e8;--low-bg:#0f3540;--info:#c4a6ff;--info-bg:#2e2250;--ok:#4ade80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1120px;margin:0 auto;padding:32px 16px 64px}
header{display:flex;gap:24px;align-items:center;flex-wrap:wrap;margin-bottom:24px}
h1{font-size:22px;margin:0 0 4px}h2{font-size:13px;text-transform:uppercase;letter-spacing:.06em;
color:var(--mute);margin:0 0 12px}.sub{color:var(--mute);margin:0}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin-top:10px}
.chip{border:1px solid var(--line);background:var(--card);border-radius:99px;padding:2px 10px;font-size:13px}
.grid{display:grid;grid-template-columns:minmax(0,1.25fr) minmax(0,1fr);gap:20px}
@media (max-width:820px){.grid{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px}
.ad{white-space:pre-wrap;word-wrap:break-word;font-size:14.5px}
mark{border-radius:4px;padding:0 2px;color:inherit;border-bottom:2px solid}
mark.high{background:var(--high-bg);border-color:var(--high)}
mark.medium{background:var(--medium-bg);border-color:var(--medium)}
mark.low{background:var(--low-bg);border-color:var(--low)}
mark.info{background:transparent;border-color:var(--info);border-bottom-style:dotted}
ol{list-style:none;margin:0;padding:0;display:grid;gap:12px}
li{border-left:3px solid;padding:2px 0 2px 12px}li.high{border-color:var(--high)}
li.medium{border-color:var(--medium)}li.low{border-color:var(--low)}
.tag{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.05em}
.tag.high{color:var(--high)}.tag.medium{color:var(--medium)}.tag.low{color:var(--low)}
.meta{color:var(--mute);font-size:13px}.fix{color:var(--ok);font-weight:600}
q{font-weight:600}q:before,q:after{content:'"'}
.ring text{fill:var(--ink);font-weight:700}.legend{display:flex;gap:14px;flex-wrap:wrap;margin-top:14px;font-size:13px}
footer{margin-top:28px;color:var(--mute);font-size:12.5px}
"""


def _ring(score: int) -> str:
    color = "var(--ok)" if score >= 85 else "var(--medium)" if score >= 65 else "var(--high)"
    circ = 2 * 3.14159 * 42
    return (f'<svg class="ring" width="104" height="104" viewBox="0 0 104 104" role="img" '
            f'aria-label="Score {score} out of 100">'
            f'<circle cx="52" cy="52" r="42" fill="none" stroke="var(--line)" stroke-width="10"/>'
            f'<circle cx="52" cy="52" r="42" fill="none" stroke="{color}" stroke-width="10" '
            f'stroke-linecap="round" stroke-dasharray="{circ * score / 100:.1f} {circ:.1f}" '
            f'transform="rotate(-90 52 52)"/>'
            f'<text x="52" y="60" text-anchor="middle" font-size="26">{score}</text></svg>')


def _annotated(r: Report) -> str:
    spans: dict[int, list] = {}
    for f in r.findings:
        if f.line and f.end > f.start:
            spans.setdefault(f.line, []).append(f)
    out = []
    for no, line in enumerate(r.text.splitlines(), 1):
        pos, buf = 0, []
        for f in sorted(spans.get(no, []), key=lambda f: f.start):
            if f.start < pos:
                continue
            tip = f"{f.why} {f.suggest}" + (f" Fix: {f.replace}" if f.replace else "")
            buf += [escape(line[pos:f.start]),
                    f'<mark class="{f.severity}" title="{escape(tip)}">{escape(line[f.start:f.end])}</mark>']
            pos = f.end
        out.append("".join(buf) + escape(line[pos:]))
    return "\n".join(out)


def html(r: Report) -> str:
    items = "".join(
        f'<li class="{f.severity}"><span class="tag {f.severity}">{f.severity}</span> '
        f'<span class="meta">· {f.category} · {_where(f)}</span><br>'
        + (f"<q>{escape(f.text)}</q> " if f.text else "")
        + (f'<span class="fix">→ {escape(f.replace)}</span>' if f.replace else "")
        + f"<div>{escape(f.why)} {escape(f.suggest)}</div>"
        + (f'<div class="meta">{escape(SOURCES[f.source])}</div>' if f.source else "")
        + "</li>"
        for f in r.issues) or "<li>No issues found. This ad reads as open to everyone.</li>"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Invite report</title><style>{_CSS}</style></head><body><main>
<header>{_ring(r.score)}<div><h1>{escape(r.name)} — {r.grade}</h1>
<p class="sub">{len(r.issues)} issue(s) · {sum(1 for f in r.issues if f.replace)} fixable automatically</p>
<div class="chips"><span class="chip">{r.words} words</span><span class="chip">Reading ease {r.reading_ease}</span>
<span class="chip">{r.coding}: {len(r.masculine)} masc / {len(r.feminine)} fem</span></div></div></header>
<div class="grid"><section class="card"><h2>The ad</h2><div class="ad">{_annotated(r)}</div>
<div class="legend"><span><mark class="high">high</mark></span><span><mark class="medium">medium</mark></span>
<span><mark class="low">low</mark></span><span><mark class="info">masculine-coded</mark></span></div></section>
<section class="card"><h2>What to change</h2><ol>{items}</ol></section></div>
<footer>Generated by invite. Findings are evidence-based prompts for a human editor, not legal advice.</footer>
</main></body></html>"""
