"""Render audits as Markdown, JSON, standalone SVG charts or a self-contained HTML page."""
from __future__ import annotations

import json
from dataclasses import asdict
from html import escape

from .metrics import ALPHA, FOUR_FIFTHS, Audit

ICON = {"ok": "✅ ok", "watch": "⚠️ watch", "adverse": "🚩 adverse"}
COLOR = {"ok": "#2f9e6e", "watch": "#e0a100", "adverse": "#d6453d"}


def _pct(x: float | None) -> str:
    return "—" if x is None else f"{x:.1%}"


def _p(x: float | None) -> str:
    return "ref" if x is None else ("<0.001" if x < 0.001 else f"{x:.3f}")


def _bar(ratio: float, width: int = 20) -> str:
    filled = round(min(ratio, 1) * width)
    return "█" * filled + "░" * (width - filled)


def verdict(audits: list[Audit]) -> str:
    flagged = [a for a in audits if a.has_adverse]
    if not flagged:
        watch = sum(g.status == "watch" for a in audits for g in a.groups)
        return "No statistically significant adverse impact found." + (
            f" {watch} group(s) fall below the four-fifths line on thin evidence — keep watching." if watch else "")
    worst = min((g for a in flagged for g in a.groups if g.status == "adverse"), key=lambda g: g.impact_ratio)
    return (f"Adverse impact detected in {len(flagged)} of {len(audits)} attribute(s). "
            f"Most affected: **{worst.name}** (impact ratio {worst.impact_ratio:.2f}).")


# ── Markdown ────────────────────────────────────────────────────────────────

def markdown(audits: list[Audit], source: str = "") -> str:
    out = ["# Bias Audit Report", ""]
    if source:
        out += [f"Source: `{source}` · {sum(g.n for g in audits[0].groups):,} decisions", ""]
    out += [f"> {verdict(audits)}", ""]
    for a in audits:
        has_labels = any(g.tpr is not None for g in a.groups)
        out += [f"## {a.attribute}", "", f"Reference group (highest selection rate): **{a.reference}**", ""]
        head = "| Group | N | Selected | Rate | Impact ratio | | p-value | Status |"
        rule = "|---|---:|---:|---:|---:|---|---:|---|"
        if has_labels:
            head += " TPR | FPR |"
            rule += "---:|---:|"
        out += [head, rule]
        for g in sorted(a.groups, key=lambda g: -g.impact_ratio):
            row = (f"| {g.name} | {g.n} | {g.selected} | {_pct(g.rate)} | {g.impact_ratio:.2f} "
                   f"| `{_bar(g.impact_ratio)}` | {_p(g.p_value)} | {ICON[g.status]} |")
            if has_labels:
                row += f" {_pct(g.tpr)} | {_pct(g.fpr)} |"
            out.append(row)
        if (gap := a.tpr_gap) is not None:
            out += ["", f"Equal-opportunity gap (max − min TPR among qualified people): **{gap:.1%}**"]
        out += [""] + [f"_{n}_" for n in a.notes] + [""]
    out += ["---", "",
            f"**How to read this.** Impact ratio = group selection rate ÷ reference rate. "
            f"Below **{FOUR_FIFTHS}** fails the EEOC four-fifths rule. "
            f"🚩 = below {FOUR_FIFTHS} *and* significant (two-proportion z-test, p < {ALPHA}); "
            f"⚠️ = below {FOUR_FIFTHS} but the sample is too small or noisy to be sure. "
            f"This is a screening tool, not a legal determination.", ""]
    return "\n".join(out)


# ── JSON ────────────────────────────────────────────────────────────────────

def to_json(audits: list[Audit]) -> str:
    payload = []
    for a in audits:
        d = asdict(a)
        for gd, g in zip(d["groups"], a.groups):
            gd.update(rate=g.rate, status=g.status)
        d.update(has_adverse=a.has_adverse, tpr_gap=a.tpr_gap)
        payload.append(d)
    return json.dumps({"verdict": verdict(audits).replace("**", ""), "audits": payload}, indent=2)


# ── SVG / HTML ──────────────────────────────────────────────────────────────

def svg(audit: Audit, width: int = 640) -> str:
    """Horizontal bar chart of impact ratios with the four-fifths line."""
    groups = sorted(audit.groups, key=lambda g: -g.impact_ratio)
    label_w, row_h, top, pad = 170, 26, 34, 56
    plot_w = width - label_w - pad
    height = top + row_h * len(groups) + 24
    x = lambda r: label_w + min(r, 1.0) * plot_w  # noqa: E731
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="12" role="img" '
        f'aria-label="Impact ratios by {escape(audit.attribute)}">',
        f'<rect width="{width}" height="{height}" fill="#ffffff" rx="8"/>',
        f'<text x="16" y="21" font-size="14" font-weight="600" fill="#1f2328">'
        f'Impact ratio by {escape(audit.attribute)}</text>',
    ]
    for i, g in enumerate(groups):
        y = top + i * row_h
        parts += [
            f'<text x="{label_w - 8}" y="{y + 15}" text-anchor="end" fill="#1f2328">{escape(g.name)}</text>',
            f'<rect x="{label_w}" y="{y + 4}" width="{plot_w}" height="16" fill="#eef0f2" rx="3"/>',
            f'<rect x="{label_w}" y="{y + 4}" width="{x(g.impact_ratio) - label_w:.1f}" height="16" '
            f'fill="{COLOR[g.status]}" rx="3"><title>{escape(g.name)}: {g.impact_ratio:.2f} '
            f'({g.selected}/{g.n} selected)</title></rect>',
            f'<text x="{x(g.impact_ratio) + 6:.1f}" y="{y + 16}" fill="#57606a">{g.impact_ratio:.2f}</text>',
        ]
    fx = x(FOUR_FIFTHS)
    parts += [
        f'<line x1="{fx:.1f}" x2="{fx:.1f}" y1="{top - 4}" y2="{height - 18}" stroke="#1f2328" '
        f'stroke-dasharray="4 3"/>',
        f'<text x="{fx:.1f}" y="{height - 6}" text-anchor="middle" fill="#57606a">four-fifths line (0.8)</text>',
        "</svg>",
    ]
    return "\n".join(parts)


def html(audits: list[Audit], source: str = "") -> str:
    sections = []
    for a in audits:
        rows = "".join(
            f"<tr><td>{escape(g.name)}</td><td>{g.n}</td><td>{_pct(g.rate)}</td>"
            f"<td>{g.impact_ratio:.2f}</td><td>{_p(g.p_value)}</td>"
            f'<td><span class="pill {g.status}">{g.status}</span></td></tr>'
            for g in sorted(a.groups, key=lambda g: -g.impact_ratio))
        notes = "".join(f"<p class=note>{escape(n)}</p>" for n in a.notes)
        sections.append(
            f"<section><h2>{escape(a.attribute)}</h2>{svg(a)}"
            f"<table><tr><th>Group</th><th>N</th><th>Rate</th><th>Impact ratio</th><th>p</th><th>Status</th></tr>"
            f"{rows}</table>{notes}</section>")
    v = escape(verdict(audits)).replace("**", "")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bias Audit Report</title>
<style>
body{{font:15px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;max-width:760px;margin:2rem auto;padding:0 16px;color:#1f2328;background:#f6f8fa}}
section{{background:#fff;border:1px solid #d0d7de;border-radius:10px;padding:1rem 1.25rem;margin:1.25rem 0}}
svg{{width:100%;height:auto}} table{{width:100%;border-collapse:collapse;margin-top:.75rem;font-size:14px}}
th,td{{text-align:left;padding:.35rem .5rem;border-bottom:1px solid #eaeef2}}
.verdict{{background:#fff;border-left:4px solid #0969da;padding:.75rem 1rem;border-radius:6px}}
.pill{{padding:.1rem .5rem;border-radius:99px;color:#fff;font-size:12px}}
.ok{{background:{COLOR['ok']}}} .watch{{background:{COLOR['watch']}}} .adverse{{background:{COLOR['adverse']}}}
.note,footer{{color:#57606a;font-size:13px}}
</style></head><body>
<h1>Bias Audit Report</h1><p class=note>{escape(source)}</p><p class=verdict>{v}</p>
{''.join(sections)}
<footer>Impact ratio = group selection rate ÷ highest group's rate. Below {FOUR_FIFTHS} fails the four-fifths rule;
“adverse” also requires p &lt; {ALPHA}. Screening aid, not a legal determination.</footer>
</body></html>"""


RENDERERS = {
    "md": lambda audits, src: markdown(audits, src),
    "json": lambda audits, src: to_json(audits),
    "html": lambda audits, src: html(audits, src),
    "svg": lambda audits, src: "\n\n".join(svg(a) for a in audits),
}
