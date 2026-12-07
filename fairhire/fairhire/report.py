"""Render an Audit as terminal text, Markdown, JSON, SVG or a self-contained HTML page."""

import json
from dataclasses import asdict
from datetime import date
from html import escape

from .audit import EXCLUDED, FLAG, OK, REFERENCE, WATCH, Audit, DimensionResult

ICON = {REFERENCE: "◆", OK: "✓", WATCH: "▲", FLAG: "✖", EXCLUDED: "·"}
LABEL = {
    REFERENCE: "reference", OK: "ok", WATCH: "watch",
    FLAG: "adverse impact", EXCLUDED: "excluded (small)",
}


def _fmt_ratio(v: float | None) -> str:
    return "—" if v is None else f"{v:.2f}"


def _fmt_p(v: float | None) -> str:
    return "—" if v is None else ("<0.001" if v < 0.001 else f"{v:.3f}")


def _verdict(a: Audit) -> str:
    if a.flags:
        return f"{len(a.flags)} categor{'y shows' if len(a.flags) == 1 else 'ies show'} statistically significant adverse impact."
    if a.watches:
        return "No significant adverse impact, but some categories need a closer look."
    return "No adverse impact detected at the configured thresholds."


def _rate_name(a: Audit) -> str:
    return "Scoring rate" if a.dataset.mode == "scoring" else "Selection rate"


# ── terminal ────────────────────────────────────────────────────────────────

def to_text(a: Audit) -> str:
    out = [f"fairhire · {len(a.dataset.records):,} applicants · {a.dataset.mode} mode", ""]
    for d in a.dimensions:
        out.append(f"{d.name}  (unknown: {d.unknown})")
        for g in d.groups:
            bar = "█" * round((g.impact_ratio or 0) * 20)
            out.append(
                f"  {ICON[g.status]} {g.category:<36.36} {g.rate:6.1%}  "
                f"IR {_fmt_ratio(g.impact_ratio):>4}  p {_fmt_p(g.p_value):>6}  {bar}"
            )
        out.append("")
    out.append(_verdict(a))
    return "\n".join(out)


# ── markdown ────────────────────────────────────────────────────────────────

def to_markdown(a: Audit) -> str:
    ds, s = a.dataset, a.settings
    md = [
        "# Bias Audit Report",
        "",
        f"**{_verdict(a)}**",
        "",
        f"- Applicants analysed: **{len(ds.records):,}** (rows dropped for missing outcome: {ds.dropped})",
        f"- Mode: **{ds.mode}**" + (f" (median score cut-off: {ds.cutoff:g})" if ds.cutoff is not None else ""),
        f"- Thresholds: impact ratio < {s.threshold}, p < {s.alpha}, categories under {s.min_share:.0%} excluded",
        "",
    ]
    for d in a.dimensions:
        md += [
            f"## {d.name}",
            "",
            f"| Category | Applicants | {_rate_name(a)} | Impact ratio | p-value | Status |",
            "|---|---:|---:|---:|---:|---|",
        ]
        md += [
            f"| {g.category} | {g.n:,} | {g.rate:.1%} | {_fmt_ratio(g.impact_ratio)} "
            f"| {_fmt_p(g.p_value)} | {ICON[g.status]} {LABEL[g.status]} |"
            for g in d.groups
        ]
        md += ["", f"_Unknown category: {d.unknown:,} applicants._", ""]
    return "\n".join(md)


# ── json ────────────────────────────────────────────────────────────────────

def to_json(a: Audit) -> str:
    ds = a.dataset
    payload = {
        "applicants": len(ds.records),
        "dropped": ds.dropped,
        "mode": ds.mode,
        "cutoff": ds.cutoff,
        "settings": asdict(a.settings),
        "verdict": _verdict(a),
        "dimensions": [asdict(d) for d in a.dimensions],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


# ── svg chart ───────────────────────────────────────────────────────────────

SVG_STYLE = """
.fh-t{font:12px system-ui,-apple-system,Segoe UI,sans-serif;fill:#1f2328}
.fh-m{fill:#656d76}.fh-g{stroke:#d0d7de}.fh-bg{fill:#ffffff}
.fh-reference{fill:#5468d4}.fh-ok{fill:#2e9e6b}.fh-watch{fill:#d4930f}
.fh-flag{fill:#d1435b}.fh-excluded{fill:#a0a7b0}.fh-th{stroke:#d1435b}
@media (prefers-color-scheme:dark){
.fh-t{fill:#e6edf3}.fh-m{fill:#8d96a0}.fh-g{stroke:#30363d}.fh-bg{fill:#0d1117}}
"""


def to_svg(d: DimensionResult, threshold: float = 0.8, standalone: bool = False) -> str:
    """Horizontal impact-ratio bars with the four-fifths line marked."""
    longest = max((len(g.category) for g in d.groups), default=10)
    label_w, bar_w, row_h, top = 20 + round(6.6 * longest), 340, 28, 34  # ~6.6px per 12px glyph
    width, height = label_w + bar_w + 120, top + row_h * len(d.groups) + 14
    x0 = label_w
    xt = x0 + threshold * bar_w

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" role="img" aria-label="Impact ratios by {escape(d.name)}">'
    ]
    if standalone:
        parts.append(f"<style>{SVG_STYLE}</style>")
        parts.append(f'<rect class="fh-bg" width="{width}" height="{height}" rx="8"/>')
        parts.append(f'<text class="fh-t" x="12" y="20" font-weight="600">{escape(d.name)}</text>')
    for tick in (0, 0.5, 1.0):
        x = x0 + tick * bar_w
        parts.append(f'<line class="fh-g" x1="{x}" x2="{x}" y1="{top - 6}" y2="{height - 10}"/>')
        parts.append(f'<text class="fh-t fh-m" x="{x}" y="{top - 10}" text-anchor="middle">{tick:g}</text>')

    parts.append(
        f'<line class="fh-th" x1="{xt}" x2="{xt}" y1="{top - 6}" y2="{height - 10}" '
        f'stroke-width="1.5" stroke-dasharray="4 3"/>'
    )
    parts.append(f'<text class="fh-t" x="{xt}" y="{top - 22}" text-anchor="middle" style="fill:#d1435b">⅘ rule</text>')

    for i, g in enumerate(d.groups):
        y = top + i * row_h
        ratio = g.impact_ratio or 0
        parts.append(
            f'<text class="fh-t{" fh-m" if g.status == EXCLUDED else ""}" x="{label_w - 10}" '
            f'y="{y + 17}" text-anchor="end">{escape(g.category)}</text>'
        )
        if g.status == EXCLUDED:
            parts.append(f'<text class="fh-t fh-m" x="{x0 + 6}" y="{y + 17}">excluded · n={g.n}</text>')
            continue
        bw = max(ratio * bar_w, 2)
        note = f"{ratio:.2f}" + (f" · p {_fmt_p(g.p_value)}" if g.p_value is not None else " · ref")
        note = escape(note)
        parts.append(
            f'<rect class="fh-{g.status}" x="{x0}" y="{y + 5}" width="{bw:.1f}" height="{row_h - 10}" rx="3">'
            f"<title>{escape(g.category)}: {LABEL[g.status]}</title></rect>"
        )
        parts.append(f'<text class="fh-t fh-m" x="{x0 + bar_w + 10}" y="{y + 17}">{note}</text>')

    parts.append("</svg>")
    return "".join(parts)


# ── html ────────────────────────────────────────────────────────────────────

HTML_STYLE = """
:root{--bg:#f6f8fa;--card:#fff;--fg:#1f2328;--muted:#656d76;--line:#d0d7de;
--flag:#d1435b;--watch:#d4930f;--ok:#2e9e6b;--ref:#5468d4}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--card:#161b22;--fg:#e6edf3;--muted:#8d96a0;--line:#30363d}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:900px;margin:0 auto;padding:32px 16px 64px}
h1{margin:0 0 4px;font-size:26px}h2{margin:0 0 12px;font-size:18px}
.sub{color:var(--muted);margin:0 0 24px}
.verdict{padding:14px 18px;border-radius:10px;border-left:5px solid var(--ok);background:var(--card);margin-bottom:20px;font-weight:600}
.verdict.flag{border-color:var(--flag)}.verdict.watch{border-color:var(--watch)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:24px}
.stat{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 16px}
.stat b{display:block;font-size:24px}.stat span{color:var(--muted);font-size:13px}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:20px}
.chart{overflow-x:auto}.chart svg{max-width:100%;height:auto}
.fh-bg{fill:transparent!important}
table{width:100%;border-collapse:collapse;font-size:14px;margin-top:12px}
th,td{padding:7px 8px;border-bottom:1px solid var(--line);text-align:right}
th:first-child,td:first-child{text-align:left}th{color:var(--muted);font-weight:500}
.s{white-space:nowrap}.s-flag{color:var(--flag);font-weight:600}.s-watch{color:var(--watch)}
.s-ok{color:var(--ok)}.s-reference{color:var(--ref)}.s-excluded{color:var(--muted)}
.note{color:var(--muted);font-size:13px;margin:8px 0 0}
details{color:var(--muted);font-size:14px}summary{cursor:pointer;color:var(--fg)}
"""


def to_html(a: Audit) -> str:
    ds, s = a.dataset, a.settings
    level = FLAG if a.flags else WATCH if a.watches else OK
    stats = [
        (f"{len(ds.records):,}", "applicants analysed"),
        (ds.mode.title(), "mode" + (f" · median {ds.cutoff:g}" if ds.cutoff is not None else "")),
        (str(len(a.flags)), "adverse-impact flags"),
        (str(len(a.watches)), "categories to watch"),
    ]
    sections = []
    for d in a.dimensions:
        rows = "".join(
            f"<tr><td>{escape(g.category)}</td><td>{g.n:,}</td><td>{g.rate:.1%}</td>"
            f"<td>{_fmt_ratio(g.impact_ratio)}</td><td>{_fmt_p(g.p_value)}</td>"
            f'<td class="s s-{g.status}">{ICON[g.status]} {LABEL[g.status]}</td></tr>'
            for g in d.groups
        )
        sections.append(
            f"<section><h2>{escape(d.name)}</h2>"
            f'<div class="chart">{to_svg(d, s.threshold)}</div>'
            f"<table><thead><tr><th>Category</th><th>Applicants</th><th>{_rate_name(a)}</th>"
            f"<th>Impact ratio</th><th>p-value</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table>"
            f'<p class="note">Unknown category: {d.unknown:,} applicants · reference: {escape(d.reference or "—")}</p>'
            "</section>"
        )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bias Audit Report</title><style>{HTML_STYLE}{SVG_STYLE}</style></head>
<body><main>
<h1>Bias Audit Report</h1>
<p class="sub">Generated by fairhire on {date.today():%d %B %Y}</p>
<div class="verdict {level}">{escape(_verdict(a))}</div>
<div class="stats">{"".join(f"<div class=stat><b>{v}</b><span>{k}</span></div>" for v, k in stats)}</div>
{"".join(sections)}
<section><details><summary>Methodology</summary>
<p><b>{_rate_name(a)}</b> = share of a category that was {"scored above the sample median" if ds.mode == "scoring" else "selected"}.
<b>Impact ratio</b> = a category's rate ÷ the highest rate among eligible categories (NYC Local Law 144).
Ratios below <b>{s.threshold}</b> fail the EEOC four-fifths rule. <b>p-values</b> come from a two-sided Fisher
exact test against the reference category; p &lt; {s.alpha} means the gap is unlikely to be chance.</p>
<p><b>✖ adverse impact</b>: ratio below threshold <i>and</i> significant. <b>▲ watch</b>: only one of the two holds.
Categories under {s.min_share:.0%} of known applicants are excluded from ratios but still listed.
{ds.dropped} rows were dropped for a missing outcome.</p>
<p>This report is a screening aid, not legal advice.</p>
</details></section>
</main></body></html>
"""
