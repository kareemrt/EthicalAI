"""Render an Audit as terminal text, Markdown, JSON or a self-contained HTML page."""
from __future__ import annotations

import json
from html import escape

from .audit import Audit, Group

ICON = {"fail": "✗", "warn": "!", "info": "·"}


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1%}"


def _num(x: float | None, fmt: str = ".2f") -> str:
    return "—" if x is None else format(x, fmt)


def _row(g: Group, labels: bool) -> list[str]:
    cells = [g.name, str(g.n), _pct(g.share), str(g.selected), _pct(g.rate),
             _num(g.impact_ratio), _num(g.p_value, ".3g")]
    if labels:
        cells += [_pct(g.tpr), _pct(g.fpr)]
    return cells


def _headers(labels: bool) -> list[str]:
    h = ["Group", "n", "Share", "Selected", "Rate", "Impact ratio", "p-value"]
    return h + ["TPR", "FPR"] if labels else h


def to_text(a: Audit) -> str:
    labels = a.config.label is not None
    out = [f"fairgauge · {a.rows} rows · decision: {a.decision_rule} · overall rate {_pct(a.overall_rate)}",
           f"VERDICT: {a.verdict}", ""]
    for f in a.findings:
        out.append(f"  {ICON[f.level]} [{f.attribute}] " + (f.message if f.level == "info" else f"{f.group}: {f.message}"))
    for attr in a.attributes:
        table = [_headers(labels)] + [_row(g, labels) for g in attr.groups]
        widths = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
        out += ["", f"── {attr.name} (reference: {attr.reference}) " + "─" * 20]
        for r in table:
            out.append("  " + "  ".join(c.ljust(w) if i == 0 else c.rjust(w)
                                        for i, (c, w) in enumerate(zip(r, widths))))
    return "\n".join(out)


def to_markdown(a: Audit) -> str:
    labels = a.config.label is not None
    out = [f"# Bias audit — **{a.verdict}**", "",
           f"{a.rows} rows · decision rule: `{a.decision_rule}` · overall selection rate {_pct(a.overall_rate)}", "",
           "## Findings", ""]
    out += [f"- **{f.level.upper()}** · *{f.attribute}* · " + (f.message if f.level == "info" else f"{f.group}: {f.message}")
            for f in a.findings] or ["- None"]
    for attr in a.attributes:
        h = _headers(labels)
        out += ["", f"## {attr.name}", "", f"Reference group: **{attr.reference}**", "",
                "| " + " | ".join(h) + " |", "|" + "|".join(["---"] + ["--:"] * (len(h) - 1)) + "|"]
        out += ["| " + " | ".join(_row(g, labels)) + " |" for g in attr.groups]
    return "\n".join(out) + "\n"


def to_json(a: Audit) -> str:
    return json.dumps(a.to_dict(), indent=2)


# ── HTML ────────────────────────────────────────────────────────────────────

CSS = """
:root{--bg:#fbfaf7;--card:#fff;--ink:#1d1d1f;--muted:#6b6b70;--line:#e6e4de;--bar:#3b6fd8;
--fail:#c2410c;--warn:#b7791f;--pass:#2f855a;--info:#6b6b70;font-family:ui-sans-serif,system-ui,sans-serif}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1c1c1f;--ink:#ececee;--muted:#9a9aa2;
--line:#2c2c31;--bar:#6b9bff;--fail:#fb8a5b;--warn:#f0b54a;--pass:#5fcf8e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);line-height:1.5}
main{max-width:960px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:28px;margin:0 0 4px}h2{font-size:18px;margin:0 0 12px}.muted{color:var(--muted)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-top:20px}
.badge{display:inline-block;padding:2px 10px;border-radius:99px;color:#fff;font-weight:600;font-size:14px;vertical-align:middle}
.FAIL,.fail{background:var(--fail)}.WARN,.warn{background:var(--warn)}.PASS{background:var(--pass)}.info{background:var(--info)}
ul{padding:0;margin:0;list-style:none}li{padding:8px 0;border-top:1px solid var(--line)}li:first-child{border:0}
li .badge{font-size:11px;padding:1px 8px;margin-right:8px;text-transform:uppercase}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}
th,td{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-weight:500}
td.bad{color:var(--fail);font-weight:600}svg{width:100%;height:auto;margin:8px 0 12px}
svg text{fill:var(--ink);font-size:12px}svg .m{fill:var(--muted)}
"""


def _chart(groups: list[Group], ref_rate: float | None, ratio: float) -> str:
    row_h, label_w, width = 26, 190, 760
    plot_w = width - label_w - 60
    h = row_h * len(groups) + 24
    scale = max([g.ci[1] for g in groups] + [0.01])
    x = lambda v: label_w + v / scale * plot_w  # noqa: E731
    parts = [f'<svg viewBox="0 0 {width} {h}" role="img" aria-label="Selection rate by group">']
    for i, g in enumerate(groups):
        y = i * row_h + 4
        color = "var(--muted)" if g.excluded else (
            "var(--fail)" if g.impact_ratio is not None and g.impact_ratio < ratio else "var(--bar)")
        parts += [
            f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end">{escape(g.name[:28])}</text>',
            f'<rect x="{label_w}" y="{y + 4}" width="{x(g.rate) - label_w:.1f}" height="14" rx="3" fill="{color}" opacity=".85"/>',
            f'<line x1="{x(g.ci[0]):.1f}" x2="{x(g.ci[1]):.1f}" y1="{y + 11}" y2="{y + 11}" stroke="var(--ink)" stroke-width="1.2"/>',
            f'<text class="m" x="{x(g.ci[1]) + 6:.1f}" y="{y + 15}">{g.rate:.0%}</text>']
    if ref_rate:
        fx = x(ref_rate * ratio)
        parts += [f'<line x1="{fx:.1f}" x2="{fx:.1f}" y1="0" y2="{h - 18}" stroke="var(--fail)" stroke-dasharray="4 3"/>',
                  f'<text class="m" x="{fx:.1f}" y="{h - 4}" text-anchor="middle">{ratio:.0%} of reference</text>']
    return "".join(parts) + "</svg>"


def to_html(a: Audit, title: str = "Bias audit") -> str:
    labels = a.config.label is not None
    findings = "".join(
        f'<li><span class="badge {f.level}">{f.level}</span><b>{escape(f.attribute)}</b> · '
        + (escape(f.message) if f.level == "info" else f'{escape(f.group)} — {escape(f.message)}') + '</li>' for f in a.findings) or "<li>No findings.</li>"
    sections = []
    for attr in a.attributes:
        ref = next((g for g in attr.groups if g.name == attr.reference), None)
        rows = []
        for g in attr.groups:
            cells = _row(g, labels)
            bad = g.impact_ratio is not None and g.impact_ratio < a.config.ratio
            tds = "".join(f'<td class="bad">{escape(c)}</td>' if bad and i == 5 else f"<td>{escape(c)}</td>"
                          for i, c in enumerate(cells))
            rows.append(f"<tr>{tds}</tr>")
        sections.append(
            f'<section class="card"><h2>{escape(attr.name)}</h2>'
            f'<div class="muted">Reference group: {escape(str(attr.reference))} · bars show selection rate '
            f'with 95% Wilson interval</div>{_chart(attr.groups, ref.rate if ref else None, a.config.ratio)}'
            f'<div class="scroll"><table><tr>{"".join(f"<th>{h}</th>" for h in _headers(labels))}</tr>'
            f'{"".join(rows)}</table></div></section>')
    c = a.config
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)}</title>
<style>{CSS}</style></head><body><main>
<h1>{escape(title)} <span class="badge {a.verdict}">{a.verdict}</span></h1>
<div class="muted">{a.rows:,} rows · decision rule <code>{escape(a.decision_rule)}</code> ·
overall selection rate {_pct(a.overall_rate)} · four-fifths threshold {c.ratio:.2f} · α = {c.alpha}</div>
<section class="card"><h2>Findings</h2><ul>{findings}</ul></section>
{"".join(sections)}
<p class="muted">Generated by fairgauge. Impact ratio = group selection rate ÷ highest group rate.
A FAIL needs both a ratio below threshold and a statistically significant difference.</p>
</main></body></html>"""
