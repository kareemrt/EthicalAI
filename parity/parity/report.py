"""Render a `Report` as terminal text, Markdown, JSON, SVG charts or a standalone HTML page."""

import json
import os
import sys
from dataclasses import asdict
from datetime import date
from html import escape

from .audit import ADVERSE, EXCLUDED, PASS, REFERENCE, REVIEW, Audit, Report

ICON = {REFERENCE: "◆", PASS: "✓", REVIEW: "?", ADVERSE: "✗", EXCLUDED: "·"}


# ── formatting helpers ────────────────────────────────────────────────────────

def _pct(x: float) -> str:
    return f"{x:.1%}"


def _ratio(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}"


def _p(x: float | None) -> str:
    return "—" if x is None else "<0.001" if x < 0.001 else f"{x:.3f}"


def _summary(r: Report) -> str:
    adverse, review = len(r.adverse), len(r.review)
    if adverse:
        return f"{adverse} group{'s' * (adverse > 1)} show statistically significant adverse impact."
    if review:
        return f"No significant adverse impact, but {review} gap{'s' * (review > 1)} need more data."
    return "No adverse impact detected."


def _method(r: Report) -> str:
    outcome = (f"scoring rate (score > median {r.cutoff:g})" if r.mode == "score"
               else "selection rate")
    return (f"{outcome} · four-fifths threshold {r.threshold:g} · "
            f"α = {r.alpha:g} (Fisher exact) · groups under {r.min_share:.0%} excluded")


# ── terminal ──────────────────────────────────────────────────────────────────

def to_text(r: Report, color: bool | None = None) -> str:
    if color is None:
        color = sys.stdout.isatty() and "NO_COLOR" not in os.environ
    paint = {REFERENCE: "1", PASS: "32", REVIEW: "33", ADVERSE: "1;31", EXCLUDED: "2"}

    def c(text: str, code: str) -> str:
        return f"\033[{code}m{text}\033[0m" if color else text

    out = [c("Parity bias audit", "1") + f"  {r.source} · {r.rows:,} rows · outcome: {r.outcome}",
           c(_method(r), "2"), ""]
    for a in r.audits:
        width = max(len(a.attribute), *(len(g.name) for g in a.groups)) + 2
        out.append(c(f"{a.attribute:<{width}}", "1;4") +
                   f"{'n':>7} {'share':>7} {'rate':>7} {'impact':>7} {'p':>7}  status")
        for g in a.groups:
            status = f"{ICON[g.status]} {g.status}" + (f" ({g.note})" if g.note else "")
            out.append(f"{g.name:<{width}}{g.total:>7,} {_pct(g.share):>7} {_pct(g.rate):>7} "
                       f"{_ratio(g.impact_ratio):>7} {_p(g.p_value):>7}  " + c(status, paint[g.status]))
        out.append("")
    verdict = ADVERSE if r.adverse else REVIEW if r.review else PASS
    out.append(c(_summary(r), paint[verdict]))
    if r.dropped:
        out.append(c(f"{r.dropped:,} rows skipped: missing or unreadable '{r.outcome}'.", "2"))
    return "\n".join(out)


# ── markdown ──────────────────────────────────────────────────────────────────

def to_markdown(r: Report) -> str:
    out = [f"# Bias audit: `{r.source}`", "",
           f"**{_summary(r)}**", "",
           f"{r.rows:,} rows audited · outcome `{r.outcome}` · {_method(r)} · {date.today()}", ""]
    for a in r.audits:
        out += [f"## {a.attribute}", "",
                "| Group | n | Share | Rate (95% CI) | Impact ratio | p | Status |",
                "|---|--:|--:|--:|--:|--:|---|"]
        for g in a.groups:
            ci = f"{_pct(g.rate)} ({g.ci[0]:.0%}–{g.ci[1]:.0%})"
            status = f"{ICON[g.status]} {g.status}" + (f" — {g.note}" if g.note else "")
            out.append(f"| {g.name} | {g.total:,} | {_pct(g.share)} | {ci} | "
                       f"{_ratio(g.impact_ratio)} | {_p(g.p_value)} | {status} |")
        out.append("")
    return "\n".join(out)


# ── json ──────────────────────────────────────────────────────────────────────

def to_json(r: Report) -> str:
    data = asdict(r)
    data["summary"] = _summary(r)
    return json.dumps(data, indent=2, ensure_ascii=False)


# ── svg chart ─────────────────────────────────────────────────────────────────

SVG_STYLE = """
  .bg{fill:#fff}.t{fill:#1f2328}.m{fill:#59636e}.grid{stroke:#d1d9e0}.ln{stroke:#1f2328}.v{paint-order:stroke;stroke:#fff;stroke-width:4px}
  .reference,.pass{fill:#2da44e}.review{fill:#d4a72c}.adverse{fill:#cf222e}.excluded{fill:#afb8c1}
  @media (prefers-color-scheme:dark){.bg{fill:#0d1117}.t{fill:#e6edf3}.m{fill:#9198a1}
  .grid{stroke:#30363d}.ln{stroke:#e6edf3}.v{stroke:#0d1117}.reference,.pass{fill:#3fb950}.review{fill:#d29922}
  .adverse{fill:#f85149}.excluded{fill:#484f58}}
  text{font:13px -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
"""


def to_svg(a: Audit, threshold: float = 0.8, width: int = 720) -> str:
    """Horizontal bar chart of impact ratios, with the four-fifths line drawn in."""
    label_w = min(260, 24 + 7 * max(len(g.name) for g in a.groups))
    bar_h, gap, top, right = 22, 10, 44, 64
    plot_w = width - label_w - right
    height = top + len(a.groups) * (bar_h + gap) + 26
    scale = max([1.0, *(g.impact_ratio or 0 for g in a.groups)])
    x = lambda v: label_w + plot_w * v / scale  # noqa: E731

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
             f'width="{width}" height="{height}" role="img" '
             f'aria-label="Impact ratios by {escape(a.attribute)}"><style>{SVG_STYLE}</style>',
             f'<rect class="bg" width="{width}" height="{height}" rx="8"/>',
             f'<text class="t" x="16" y="26" font-weight="600">Impact ratio by {escape(a.attribute)}</text>']
    for tick in [t / 4 for t in range(int(scale * 4) + 1)]:
        parts.append(f'<line class="grid" x1="{x(tick):.1f}" x2="{x(tick):.1f}" y1="{top - 6}" '
                     f'y2="{height - 22}"/><text class="m" x="{x(tick):.1f}" y="{height - 6}" '
                     f'text-anchor="middle" font-size="11">{tick:g}</text>')
    for i, g in enumerate(a.groups):
        y = top + i * (bar_h + gap)
        ir = g.impact_ratio or 0
        parts.append(f'<text class="t" x="{label_w - 10}" y="{y + 15}" text-anchor="end">'
                     f'{escape(g.name)}</text>')
        if g.status == EXCLUDED:
            parts.append(f'<text class="m" x="{label_w + 6}" y="{y + 15}" font-style="italic">'
                         f'excluded · {escape(g.note)}</text>')
            continue
        parts.append(f'<rect class="{g.status}" x="{label_w}" y="{y}" width="{max(2, x(ir) - label_w):.1f}" '
                     f'height="{bar_h}" rx="3"><title>{escape(g.name)}: {ir:.2f} '
                     f'({g.status})</title></rect>'
                     f'<text class="t v" x="{x(ir) + 6:.1f}" y="{y + 15}" font-size="12">{ir:.2f}</text>')
    parts.append(f'<line class="ln" x1="{x(threshold):.1f}" x2="{x(threshold):.1f}" y1="{top - 10}" '
                 f'y2="{height - 22}" stroke-dasharray="4 3" stroke-width="1.5"/>'
                 f'<text class="m" x="{x(threshold) + 4:.1f}" y="{top - 14}" font-size="11">'
                 f'{threshold:g} threshold</text></svg>')
    return "".join(parts)


# ── html ──────────────────────────────────────────────────────────────────────

HTML_STYLE = """
:root{--bg:#f6f8fa;--card:#fff;--t:#1f2328;--m:#59636e;--b:#d1d9e0;--ok:#1a7f37;--warn:#9a6700;--bad:#cf222e}
@media (prefers-color-scheme:dark){:root{--bg:#010409;--card:#0d1117;--t:#e6edf3;--m:#9198a1;--b:#30363d;
--ok:#3fb950;--warn:#d29922;--bad:#f85149}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--t);
font:15px/1.5 -apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif}
main{max-width:820px;margin:0 auto;padding:40px 16px}h1{margin:0 0 4px;font-size:26px}
h2{font-size:18px;margin:0 0 12px}.m{color:var(--m)}.card{background:var(--card);border:1px solid var(--b);
border-radius:10px;padding:20px;margin:20px 0;overflow-x:auto}.verdict{font-size:18px;font-weight:600;
border-left:4px solid;padding-left:12px}.adverse{color:var(--bad)}.review{color:var(--warn)}
.pass,.reference{color:var(--ok)}.excluded{color:var(--m)}svg{max-width:100%;height:auto;display:block}
table{border-collapse:collapse;width:100%;margin-top:14px;font-size:14px}th,td{padding:7px 8px;
border-bottom:1px solid var(--b);text-align:right;white-space:nowrap}th:first-child,td:first-child,
td:last-child,th:last-child{text-align:left}th{color:var(--m);font-weight:500}small{color:var(--m)}
.stats{display:flex;gap:28px;flex-wrap:wrap;margin-top:16px}.stats b{display:block;font-size:22px}
footer{font-size:13px;color:var(--m);margin-top:32px}
"""


def to_html(r: Report) -> str:
    verdict = ADVERSE if r.adverse else REVIEW if r.review else PASS
    stats = [(f"{r.rows:,}", "rows audited"), (str(len(r.audits)), "attributes"),
             (str(len(r.adverse)), "adverse"), (str(len(r.review)), "need review")]
    body = [f"<h1>Bias audit</h1><div class='m'>{escape(r.source)} · outcome "
            f"<code>{escape(r.outcome)}</code> · {date.today()}</div>",
            f"<div class='card'><div class='verdict {verdict}'>{escape(_summary(r))}</div>"
            "<div class='stats'>" + "".join(f"<div><b>{v}</b><small>{k}</small></div>" for v, k in stats)
            + f"</div><p class='m'><small>{escape(_method(r))}</small></p></div>"]
    for a in r.audits:
        rows = "".join(
            f"<tr><td>{escape(g.name)}</td><td>{g.total:,}</td><td>{_pct(g.share)}</td>"
            f"<td>{_pct(g.rate)} <small>{g.ci[0]:.0%}–{g.ci[1]:.0%}</small></td>"
            f"<td>{_ratio(g.impact_ratio)}</td><td>{_p(g.p_value)}</td>"
            f"<td class='{g.status}' title='{escape(g.note)}'>{ICON[g.status]} {g.status}</td></tr>"
            for g in a.groups)
        body.append(f"<section class='card'><h2>{escape(a.attribute)}</h2>{to_svg(a, r.threshold)}"
                    "<table><tr><th>Group</th><th>n</th><th>Share</th><th>Rate · 95% CI</th>"
                    f"<th>Impact</th><th>p</th><th>Status</th></tr>{rows}</table></section>")
    body.append("<footer>Generated by Parity. Impact ratios are evidence to investigate, not a legal "
                "conclusion. Review flagged groups with domain and legal experts.</footer>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'>"
            "<meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>Bias audit · {escape(r.source)}</title><style>{HTML_STYLE}</style></head>"
            f"<body><main>{''.join(body)}</main></body></html>")
