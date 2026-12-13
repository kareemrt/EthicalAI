"""Render audits as terminal text, Markdown, JSON or a standalone HTML page."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from html import escape

from .charts import COLORS, impact_chart
from .metrics import ALPHA, FOUR_FIFTHS, AttributeAudit, GroupResult

ICON = {"adverse": "✖", "review": "▲", "ok": "✔", "reference": "★", "excluded": "·"}
MEANING = {
    "adverse": "Below 4/5ths and statistically significant — likely adverse impact.",
    "review": "Below 4/5ths but not significant — could be noise; investigate.",
    "ok": "At or above the 4/5ths threshold.",
    "reference": "Highest selection rate; the comparison baseline.",
    "excluded": "Under 2% of records or unknown — reported, not scored.",
}


def _fmt(g: GroupResult) -> list[str]:
    ratio = "—" if g.impact_ratio is None else f"{g.impact_ratio:.2f}"
    p = "—" if g.p_value is None or g.status == "reference" else (
        "<0.001" if g.p_value < 0.001 else f"{g.p_value:.3f}")
    return [g.group, str(g.n), str(g.selected), f"{g.rate:.1%}", ratio, p,
            str(g.shortfall or "—"), f"{ICON[g.status]} {g.status}"]


HEADERS = ["Group", "N", "Selected", "Rate", "Impact", "p", "Shortfall", "Status"]


def summary(audits: list[AttributeAudit]) -> tuple[int, int]:
    adverse = sum(g.status == "adverse" for a in audits for g in a.groups)
    review = sum(g.status == "review" for a in audits for g in a.groups)
    return adverse, review


def verdict(audits: list[AttributeAudit]) -> str:
    adverse, review = summary(audits)
    if adverse:
        return f"{adverse} group(s) show adverse impact; {review} need review."
    if review:
        return f"No significant adverse impact; {review} group(s) need review."
    return "No adverse impact detected at the 4/5ths threshold."


# ── text ────────────────────────────────────────────────────────────────────
def to_text(audits: list[AttributeAudit], color: bool = False) -> str:
    paint = {"adverse": "31", "review": "33", "ok": "32", "reference": "36", "excluded": "90"}
    lines = []
    for a in audits:
        rows = [HEADERS] + [_fmt(g) for g in a.groups]
        widths = [max(len(r[i]) for r in rows) for i in range(len(HEADERS))]
        lines.append(f"\n{a.attribute}  (n={a.total}, reference: {a.reference})")
        lines.append("─" * (sum(widths) + 2 * len(widths)))
        for r, g in zip(rows, [None] + a.groups):
            cells = [c.ljust(w) if i == 0 else c.rjust(w) if i < 7 else c
                     for i, (c, w) in enumerate(zip(r, widths))]
            line = "  ".join(cells).rstrip()
            if color and g is not None:
                line = f"\033[{paint[g.status]}m{line}\033[0m"
            lines.append(line)
    lines.append(f"\n{verdict(audits)}")
    return "\n".join(lines)


# ── markdown ────────────────────────────────────────────────────────────────
def to_markdown(audits: list[AttributeAudit], source: str, mode: str) -> str:
    out = [f"# Bias audit — {source}", "",
           f"*{date.today():%Y-%m-%d} · {mode} rates · 4/5ths threshold {FOUR_FIFTHS} · "
           f"α = {ALPHA}*", "", f"**{verdict(audits)}**"]
    for a in audits:
        out += ["", f"## {a.attribute}", "", f"n = {a.total} · reference group: **{a.reference}**", "",
                "| " + " | ".join(HEADERS) + " |",
                "|" + "|".join(["---"] + ["--:"] * 6 + ["---"]) + "|"]
        out += ["| " + " | ".join(_fmt(g)) + " |" for g in a.groups]
    out += ["", "**Legend** — " + " · ".join(f"{ICON[k]} *{k}*: {v}" for k, v in MEANING.items())]
    return "\n".join(out) + "\n"


# ── json ────────────────────────────────────────────────────────────────────
def to_json(audits: list[AttributeAudit], source: str, mode: str) -> str:
    adverse, review = summary(audits)
    return json.dumps({
        "source": source, "mode": mode, "date": str(date.today()),
        "threshold": FOUR_FIFTHS, "alpha": ALPHA,
        "summary": {"adverse": adverse, "review": review, "verdict": verdict(audits)},
        "attributes": [asdict(a) for a in audits],
    }, indent=2)


# ── html ────────────────────────────────────────────────────────────────────
CSS = """
:root{--bg:#fbfaf7;--fg:#1d1f1e;--mute:#6b706c;--line:#e4e1da;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#141615;--fg:#e9ebe8;--mute:#9aa19c;--line:#2a2e2c;--card:#1b1e1c}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:860px;margin:0 auto;padding:40px 16px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:19px;margin:0 0 2px}
.meta,.sub{color:var(--mute);font-size:13px}
.verdict{margin:24px 0;padding:14px 18px;border-radius:10px;border-left:5px solid;background:var(--card)}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin:20px 0}
svg{width:100%;height:auto;margin:12px 0}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}
th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child,th:last-child,td:last-child{text-align:left}
th{color:var(--mute);font-weight:600}.pill{padding:2px 8px;border-radius:99px;color:#fff;font-size:12px}
dl{display:grid;grid-template-columns:auto 1fr;gap:6px 12px;font-size:13px;color:var(--mute)}dt{font-weight:600}
"""


def to_html(audits: list[AttributeAudit], source: str, mode: str) -> str:
    adverse, review = summary(audits)
    tone = COLORS["adverse"] if adverse else COLORS["review"] if review else COLORS["ok"]
    body = []
    for a in audits:
        rows = "".join(
            "<tr>" + "".join(f"<td>{escape(c)}</td>" for c in _fmt(g)[:-1])
            + f'<td><span class="pill" style="background:{COLORS.get(g.status, "#888")}">'
              f"{g.status}</span></td></tr>"
            for g in a.groups)
        body.append(
            f"<section><h2>{escape(a.attribute)}</h2>"
            f'<div class="sub">n = {a.total} · reference group: {escape(a.reference)}</div>'
            f"{impact_chart(a)}<div class=scroll><table><tr>"
            + "".join(f"<th>{h}</th>" for h in HEADERS) + f"</tr>{rows}</table></div></section>")
    legend = "".join(f"<dt>{k}</dt><dd style='margin:0'>{v}</dd>" for k, v in MEANING.items())
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bias audit</title><style>{CSS}</style></head><body><main>
<h1>Bias audit</h1><div class="meta">{escape(source)} · {date.today():%Y-%m-%d} · {mode} rates ·
4/5ths threshold {FOUR_FIFTHS} · α = {ALPHA}</div>
<div class="verdict" style="border-color:{tone}"><strong>{escape(verdict(audits))}</strong></div>
{''.join(body)}
<section><h2>How to read this</h2><p class="sub">Impact ratio = group selection rate ÷ highest
group rate. Shortfall = extra selections that group needed to reach the 4/5ths line. p-value is a
two-proportion z-test against the reference group. This is a screening tool, not a legal opinion.</p>
<dl>{legend}</dl></section></main></body></html>
"""
