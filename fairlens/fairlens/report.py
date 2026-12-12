"""Render an Audit as Markdown, JSON, a standalone HTML page, or an SVG chart."""

from __future__ import annotations

import json
from dataclasses import asdict
from html import escape

from .metrics import FAIL, PASS, WARN, Audit, AttributeAudit

ICON = {PASS: "✅", WARN: "⚠️", FAIL: "❌"}
COLOR = {PASS: "#1f9d74", WARN: "#d4a017", FAIL: "#d9534f"}

FLAG_TEXT = {
    "adverse-impact": "impact ratio below threshold",
    "significant": "gap is statistically significant",
    "equal-opportunity-gap": "qualified candidates selected less often",
    "small-sample": "too few records to conclude",
}


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1%}"


# ---------------------------------------------------------------- JSON
def to_json(a: Audit) -> str:
    data = asdict(a)
    data["status"] = a.status
    for attr, src in zip(data["attributes"], a.attributes):
        attr["status"] = src.status
        for g, gs in zip(attr["groups"], src.groups):
            g["status"] = gs.status
    return json.dumps(data, indent=2)


# ---------------------------------------------------------------- SVG
def to_svg(attr: AttributeAudit, threshold: float = 0.8, width: int = 640) -> str:
    """Horizontal bar chart of impact ratios with the threshold marked."""
    row_h, top, left, right = 34, 44, 170, 70
    height = top + row_h * len(attr.groups) + 28
    plot_w = width - left - right
    x = lambda v: left + min(v, 1.0) * plot_w
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="13">',
        f'<text x="{left}" y="20" fill="#8b949e" font-weight="600">Impact ratio by {escape(attr.attribute)}</text>',
    ]
    for i, g in enumerate(attr.groups):
        y = top + i * row_h
        c = COLOR[g.status]
        out += [
            f'<text x="{left - 10}" y="{y + 17}" text-anchor="end" fill="#8b949e">{escape(g.group)}</text>',
            f'<rect x="{left}" y="{y + 4}" width="{plot_w}" height="18" rx="4" fill="#8b949e" opacity="0.12"/>',
            f'<rect x="{left}" y="{y + 4}" width="{x(g.impact_ratio) - left:.1f}" height="18" rx="4" fill="{c}"/>',
            f'<text x="{x(g.impact_ratio) + 8:.1f}" y="{y + 17}" fill="{c}" font-weight="600">{g.impact_ratio:.2f}</text>',
        ]
    tx = x(threshold)
    bottom = top + row_h * len(attr.groups)
    out += [
        f'<line x1="{tx:.1f}" y1="{top - 6}" x2="{tx:.1f}" y2="{bottom}" stroke="#d9534f" stroke-width="1.5" stroke-dasharray="4 3"/>',
        f'<text x="{tx:.1f}" y="{bottom + 18}" text-anchor="middle" fill="#d9534f" font-size="11">{threshold:g} threshold</text>',
        "</svg>",
    ]
    return "\n".join(out)


# ---------------------------------------------------------------- Markdown
def to_markdown(a: Audit) -> str:
    has_label = any(g.tpr is not None for at in a.attributes for g in at.groups)
    lines = [
        f"# Bias audit — `{a.outcome}`",
        "",
        f"**Overall: {ICON[a.status]} {a.status}** · {a.n:,} decisions · threshold {a.threshold:g} (four-fifths rule)",
        "",
    ]
    for at in a.attributes:
        lines += [
            f"## {ICON[at.status]} {at.attribute}",
            "",
            f"Reference group: **{at.reference}** · overall selection rate {_pct(at.overall_rate)}",
            "",
        ]
        head = "| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value |"
        sep = "|---|--:|--:|---|--:|--:|"
        if has_label:
            head += " TPR | FPR |"
            sep += "--:|--:|"
        lines += [head + " Status |", sep + ":-:|"]
        for g in at.groups:
            row = (f"| {g.group} | {g.n:,} | {g.selected:,} | {_pct(g.rate)} ({_pct(g.ci[0])}–{_pct(g.ci[1])}) "
                   f"| {g.impact_ratio:.2f} | {'—' if g.group == at.reference else f'{g.p_value:.3g}'} |")
            if has_label:
                row += f" {_pct(g.tpr)} | {_pct(g.fpr)} |"
            lines.append(row + f" {ICON[g.status]} |")
        notes = [f"- **{g.group}**: " + "; ".join(FLAG_TEXT[f] for f in g.flags) for g in at.groups if g.flags]
        if notes:
            lines += ["", *notes]
        lines.append("")
    lines += [
        "---",
        "*Impact ratio = group selection rate ÷ reference group rate. Below the threshold suggests adverse impact; "
        "a p-value < 0.05 means the gap is unlikely to be chance. This report is evidence for human review, "
        "not a legal determination.*",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------- HTML
CSS = """
:root{--bg:#fbfbfa;--fg:#1f2328;--muted:#656d76;--card:#fff;--line:#d0d7de}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--card:#161b22;--line:#30363d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:920px;margin:0 auto;padding:32px 16px}h1{margin:0 0 4px}.muted{color:var(--muted)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin:20px 0;overflow-x:auto}
.pill{display:inline-block;padding:2px 10px;border-radius:999px;color:#fff;font-weight:600;font-size:13px}
table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right}
th:first-child,td:first-child{text-align:left}svg{max-width:100%;height:auto}ul{margin:8px 0 0;padding-left:20px}
"""


def to_html(a: Audit) -> str:
    pill = lambda s: f'<span class="pill" style="background:{COLOR[s]}">{s}</span>'
    parts = [
        f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>Bias audit</title><style>{CSS}</style></head><body><main>",
        f"<h1>Bias audit — <code>{escape(a.outcome)}</code></h1>",
        f"<p class='muted'>{pill(a.status)} &nbsp;{a.n:,} decisions · threshold {a.threshold:g}</p>",
    ]
    for at in a.attributes:
        rows = "".join(
            f"<tr><td>{escape(g.group)}</td><td>{g.n:,}</td><td>{_pct(g.rate)}</td>"
            f"<td>{_pct(g.ci[0])}–{_pct(g.ci[1])}</td><td>{g.impact_ratio:.2f}</td>"
            f"<td>{'—' if g.group == at.reference else f'{g.p_value:.3g}'}</td><td>{_pct(g.tpr)}</td><td>{pill(g.status)}</td></tr>"
            for g in at.groups
        )
        notes = "".join(
            f"<li><b>{escape(g.group)}</b>: {'; '.join(FLAG_TEXT[f] for f in g.flags)}</li>" for g in at.groups if g.flags
        )
        parts.append(
            f"<section class='card'><h2>{escape(at.attribute)} {pill(at.status)}</h2>"
            f"<p class='muted'>Reference: <b>{escape(at.reference)}</b> · overall rate {_pct(at.overall_rate)}</p>"
            f"{to_svg(at, a.threshold)}"
            f"<table><thead><tr><th>Group</th><th>n</th><th>Rate</th><th>95% CI</th><th>Impact</th><th>p</th><th>TPR</th><th></th></tr></thead>"
            f"<tbody>{rows}</tbody></table>{f'<ul>{notes}</ul>' if notes else ''}</section>"
        )
    parts.append("<p class='muted'>Evidence for human review, not a legal determination.</p></main></body></html>")
    return "".join(parts)


RENDERERS = {"md": to_markdown, "json": to_json, "html": to_html}
