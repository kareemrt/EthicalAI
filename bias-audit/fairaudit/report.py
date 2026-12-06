"""Render audit results as text, Markdown, JSON, or a self-contained HTML page."""

import json
from dataclasses import asdict
from datetime import date
from html import escape

from .metrics import EXCLUDED, FAIL, PASS, WARN

ICON = {PASS: "✓", WARN: "!", FAIL: "✗", EXCLUDED: "–"}
WORD = {PASS: "PASS", WARN: "REVIEW", FAIL: "FAIL", EXCLUDED: "n/a"}


def _pct(x):
    return "—" if x is None else f"{x:.1%}"


def _num(x, digits=2):
    return "—" if x is None else f"{x:.{digits}f}"


def _p(x):
    return "—" if x is None else "<0.001" if x < 0.001 else f"{x:.3f}"


def _summary(audits):
    worst = {a.status for a in audits}
    if FAIL in worst:
        return FAIL, "Adverse impact detected — at least one group is selected at a significantly lower rate."
    if WARN in worst:
        return WARN, "Possible adverse impact — gaps found that need human review."
    return PASS, "No adverse impact found at the chosen threshold."


def _has_labels(audits):
    return any(g.tpr is not None for a in audits for g in a.groups)


# ── plain text ──────────────────────────────────────────────────────────────

def to_text(audits, threshold=0.8):
    status, line = _summary(audits)
    labels = _has_labels(audits)
    out = [f"{ICON[status]} {WORD[status]}: {line}", ""]
    for a in audits:
        out.append(f"■ {a.attribute}   (reference: {a.reference or '—'})")
        head = f"  {'group':<28}{'n':>6}{'rate':>9}{'ratio':>8}{'p':>8}"
        head += f"{'TPR':>8}" if labels else ""
        out.append(head + "   status")
        for g in a.groups:
            row = (f"  {g.group[:27]:<28}{g.n:>6}{_pct(g.rate):>9}"
                   f"{_num(g.impact_ratio):>8}{_p(g.p_value):>8}")
            row += f"{_pct(g.tpr):>8}" if labels else ""
            out.append(f"{row}   {ICON[g.status]} {WORD[g.status]}")
            out += [f"{'':>32}↳ {n}" for n in g.notes if g.status != PASS]
        out.append("")
    out.append(f"Threshold: impact ratio ≥ {threshold} (four-fifths rule).")
    return "\n".join(out)


# ── markdown ────────────────────────────────────────────────────────────────

def to_markdown(audits, threshold=0.8):
    status, line = _summary(audits)
    labels = _has_labels(audits)
    out = [f"# Bias audit — {date.today():%Y-%m-%d}", "",
           f"**{WORD[status]}** — {line}", ""]
    for a in audits:
        out += [f"## {a.attribute}", "", f"Reference category: **{a.reference or '—'}**", ""]
        cols = ["Group", "n", "Selection rate", "Impact ratio", "p-value"]
        cols += ["TPR", "FPR"] if labels else []
        cols += ["Status"]
        out += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for g in a.groups:
            cells = [g.group, str(g.n), _pct(g.rate), _num(g.impact_ratio), _p(g.p_value)]
            cells += [_pct(g.tpr), _pct(g.fpr)] if labels else []
            cells += [f"{ICON[g.status]} {WORD[g.status]}"]
            out.append("| " + " | ".join(cells) + " |")
        out.append("")
    out.append(f"_Threshold: impact ratio ≥ {threshold}. Significance: two-proportion z-test vs. reference._")
    return "\n".join(out)


# ── json ────────────────────────────────────────────────────────────────────

def to_json(audits, threshold=0.8):
    status, line = _summary(audits)
    return json.dumps({
        "date": date.today().isoformat(), "threshold": threshold,
        "status": status, "summary": line,
        "audits": [{"attribute": a.attribute, "reference": a.reference,
                    "status": a.status, "groups": [asdict(g) for g in a.groups]}
                   for a in audits],
    }, indent=2, ensure_ascii=False)


# ── html ────────────────────────────────────────────────────────────────────

CSS = """
:root{--bg:#fbfaf7;--fg:#1d1d1f;--mute:#6b6b70;--line:#e4e2dc;--card:#fff;
--pass:#1f8a5b;--warn:#c27c0e;--fail:#c4372d;--bar:#3d5a80;--na:#a0a0a5}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--fg:#ededef;--mute:#9a9aa1;
--line:#2c2c30;--card:#1c1c1f;--pass:#4cc38a;--warn:#e5a33b;--fail:#f06a5f;--bar:#7ea6d8;--na:#5d5d63}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif}
main{max-width:920px;margin:0 auto;padding:40px 16px 64px}
h1{font-size:28px;margin:0 0 4px;letter-spacing:-.02em}h2{font-size:18px;margin:0}
.sub{color:var(--mute);margin:0 0 24px}
.banner{display:flex;gap:12px;align-items:center;padding:14px 18px;border-radius:12px;
background:var(--card);border:1px solid var(--line);border-left:5px solid var(--c);margin-bottom:28px}
.banner b{color:var(--c)}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:20px}
.head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;flex-wrap:wrap;margin-bottom:12px}
.ref{color:var(--mute);font-size:13px}
svg{width:100%;height:auto;display:block}svg text{fill:var(--fg);font-size:12px}
.wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;margin-top:14px;font-size:13px}
th,td{padding:7px 8px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}
th:first-child,td:first-child{text-align:left}th{color:var(--mute);font-weight:500}
.tag{font-weight:600;color:var(--c)}.note{color:var(--mute);font-size:12px;white-space:normal;text-align:left}
footer{color:var(--mute);font-size:12px;margin-top:32px}
"""

COLOR = {PASS: "var(--pass)", WARN: "var(--warn)", FAIL: "var(--fail)", EXCLUDED: "var(--na)"}


def _chart(a, threshold):
    """Horizontal bars of impact ratio, with the threshold drawn as a line."""
    label_w, bar_w, row_h = 190, 470, 26
    h = row_h * len(a.groups) + 28
    x = lambda v: label_w + min(v, 1.0) * bar_w
    parts = [f'<svg viewBox="0 0 {label_w + bar_w + 60} {h}" role="img" '
             f'aria-label="Impact ratio by group for {escape(a.attribute)}">']
    # Threshold line first so bars and labels draw on top of it.
    tx, bottom = x(threshold), row_h * len(a.groups) + 4
    parts.append(f'<line x1="{tx}" x2="{tx}" y1="0" y2="{bottom}" stroke="var(--fg)" stroke-dasharray="4 3" opacity=".6"/>')
    parts.append(f'<text x="{tx}" y="{bottom + 16}" text-anchor="middle" fill="var(--mute)">{threshold} threshold</text>')
    for i, g in enumerate(a.groups):
        y = i * row_h + 4
        parts.append(f'<text x="{label_w - 10}" y="{y + 15}" text-anchor="end">{escape(g.group[:28])}</text>')
        parts.append(f'<rect x="{label_w}" y="{y + 3}" width="{bar_w}" height="16" rx="3" fill="var(--line)" opacity=".5"/>')
        if g.impact_ratio is not None:
            parts.append(f'<rect x="{label_w}" y="{y + 3}" width="{x(g.impact_ratio) - label_w:.1f}" '
                         f'height="16" rx="3" fill="{COLOR[g.status]}"/>')
            parts.append(f'<text x="{x(g.impact_ratio) + 6:.1f}" y="{y + 15}">{g.impact_ratio:.2f}</text>')
        else:
            parts.append(f'<text x="{label_w + 6}" y="{y + 15}" fill="var(--mute)">excluded</text>')
    parts.append("</svg>")
    return "".join(parts)


def to_html(audits, threshold=0.8, title="Bias audit"):
    status, line = _summary(audits)
    labels = _has_labels(audits)
    today = date.today()
    body = [f"<h1>{escape(title)}</h1>",
            f'<p class="sub">Generated {today:%B} {today.day}, {today.year} · threshold {threshold}</p>',
            f'<div class="banner" style="--c:{COLOR[status]}"><b>{WORD[status]}</b><span>{escape(line)}</span></div>']
    for a in audits:
        rows = []
        for g in a.groups:
            cells = [escape(g.group), g.n, _pct(g.rate), _num(g.impact_ratio), _p(g.p_value)]
            cells += [_pct(g.tpr), _pct(g.fpr)] if labels else []
            tds = "".join(f"<td>{c}</td>" for c in cells)
            rows.append(f'<tr>{tds}<td class="tag" style="--c:{COLOR[g.status]}">{WORD[g.status]}</td></tr>')
            if g.notes and g.status != PASS:
                rows.append(f'<tr><td class="note" colspan="{len(cells) + 1}">↳ {escape("; ".join(g.notes))}</td></tr>')
        head = ["Group", "n", "Selection rate", "Impact ratio", "p-value"] + (["TPR", "FPR"] if labels else []) + ["Status"]
        body.append(
            f'<section class="card"><div class="head"><h2>{escape(a.attribute)}</h2>'
            f'<span class="ref">reference: {escape(a.reference or "—")}</span></div>'
            f'{_chart(a, threshold)}<div class="wrap"><table><tr>'
            + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join(rows)
            + "</table></div></section>")
    body.append("<footer>Impact ratio = group selection rate ÷ rate of the most-selected group. "
                "“FAIL” = below threshold and significant (p &lt; 0.05); “REVIEW” = below threshold "
                "but could be chance, or qualified candidates are selected less often. "
                "Generated by fairaudit.</footer>")
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{escape(title)}</title><style>{CSS}</style></head>"
            f"<body><main>{''.join(body)}</main></body></html>")


RENDERERS = {"text": to_text, "md": to_markdown, "json": to_json, "html": to_html}
