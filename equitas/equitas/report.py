"""Render an Audit as terminal text, Markdown, HTML or JSON."""

from __future__ import annotations

import json
from datetime import date
from html import escape

from .audit import Audit, Dimension, Group
from .charts import COLORS, impact_chart

ICON = {"ok": "✅", "warn": "⚠️", "fail": "❌"}
VERDICT = {
    "ok": "No adverse impact detected",
    "warn": "Possible adverse impact - review recommended",
    "fail": "Adverse impact detected",
}


def _fmt(v: float | None, pct: bool = False) -> str:
    if v is None:
        return "-"
    return f"{v:.1%}" if pct else f"{v:.2f}"


def _ir(v: float | None) -> str:
    return "-" if v is None else f"{v:.3f}"


def _p(v: float | None) -> str:
    return "ref" if v is None else ("<0.001" if v < 0.001 else f"{v:.3f}")


def _has_labels(a: Audit) -> bool:
    return any(g.tpr is not None for d in a.dimensions for g in d.groups)


def _findings(a: Audit) -> list[str]:
    """Plain-language sentences a non-statistician can act on."""
    lines = []
    flagged = sorted(a.flagged, key=lambda f: (f[1].status != "fail", f[1].impact_ratio or 0))
    for dim, g in flagged:
        ref = next(d.reference for d in a.dimensions if d.name == dim)
        if g.status == "fail":
            lines.append(
                f"**{g.name}** ({dim}) is selected at {g.rate:.1%} vs {ref} - an impact ratio of "
                f"{g.impact_ratio:.3f}, statistically significant (p {_p(g.p_value)})."
            )
        else:
            why = f"too little data to be conclusive ({', '.join(g.notes)})" if g.notes else f"the gap is not statistically significant (p {_p(g.p_value)})"
            lines.append(f"**{g.name}** ({dim}) has an impact ratio of {g.impact_ratio:.3f}, but {why} - monitor.")
    return lines


# --------------------------------------------------------------------------- #
# Terminal


def to_text(a: Audit, color: bool = True) -> str:
    c = (lambda code, s: f"\033[{code}m{s}\033[0m") if color else (lambda code, s: s)
    tint = {"ok": "32", "warn": "33", "fail": "31"}
    out = [
        c("1", f"equitas · bias audit of {a.source or 'dataset'}"),
        f"{a.rows:,} decisions · outcome: {a.outcome_rule} · overall selection rate {a.overall_rate:.1%}",
        c("1;" + tint[a.status], f"{ICON[a.status]}  {VERDICT[a.status]}"),
    ]
    for d in a.dimensions:
        out += ["", c("1", f"▸ {d.name}") + c("2", f"  (reference: {d.reference})")]
        out.append(c("2", f"  {'group':<28}{'n':>7}{'rate':>9}{'impact':>9}{'p':>9}  status"))
        for g in d.groups:
            name = g.name if len(g.name) <= 27 else g.name[:26] + "…"
            note = f"  {', '.join(g.notes)}" if g.notes else ""
            out.append(
                f"  {name:<28}{g.n:>7,}{g.rate:>9.1%}{_ir(g.impact_ratio):>9}{_p(g.p_value):>9}  "
                + c(tint[g.status], g.status.upper()) + c("2", note)
            )
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Markdown


def _md_table(d: Dimension, labels: bool) -> list[str]:
    head = "| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value | Status |"
    sep = "|---|---:|---:|---|---:|---:|:---:|"
    if labels:
        head, sep = head[:-9] + "| TPR | FPR | Status |", sep[:-6] + "|---:|---:|:---:|"
    rows = [head, sep]
    for g in d.groups:
        name = f"{g.name} *({', '.join(g.notes)})*" if g.notes else g.name
        cells = [name, f"{g.n:,}", f"{g.selected:,}", f"{g.rate:.1%} ({g.ci[0]:.1%}–{g.ci[1]:.1%})",
                 _ir(g.impact_ratio), _p(g.p_value)]
        if labels:
            cells += [_fmt(g.tpr, True), _fmt(g.fpr, True)]
        rows.append("| " + " | ".join(cells + [ICON[g.status]]) + " |")
    return rows


def to_markdown(a: Audit, chart_paths: dict[str, str] | None = None) -> str:
    s, labels = a.settings, _has_labels(a)
    out = [
        f"# Bias audit · {a.source or 'dataset'}",
        "",
        f"> {ICON[a.status]} **{VERDICT[a.status]}**",
        "",
        f"- **Decisions audited:** {a.rows:,}",
        f"- **Outcome rule:** {a.outcome_rule}",
        f"- **Overall selection rate:** {a.overall_rate:.1%}",
        f"- **Generated:** {date.today().isoformat()} by equitas",
        "",
    ]
    if findings := _findings(a):
        out += ["## Key findings", ""] + [f"- {f}" for f in findings] + [""]
    for d in a.dimensions:
        out += [f"## {d.name}", "", f"Reference group: **{d.reference}** · status {ICON[d.status]}", ""]
        if chart_paths and d.name in chart_paths:
            out += [f"![Impact ratio by {d.name}]({chart_paths[d.name]})", ""]
        out += _md_table(d, labels)
        if d.tpr_gap is not None:
            out += ["", f"Equal-opportunity gap (TPR spread): **{d.tpr_gap:.1%}** · "
                        f"false-positive-rate spread: **{_fmt(d.fpr_gap, True)}**"]
        out.append("")
    out += [
        "## Method",
        "",
        f"- **Impact ratio** = group selection rate ÷ reference group rate. Below **{s.impact_threshold:.2f}** "
        "fails the EEOC four-fifths rule (also the metric NYC Local Law 144 requires).",
        f"- **p-value** compares each group to the reference (Fisher exact for sparse cells, otherwise "
        f"two-proportion z-test). ❌ = ratio below threshold **and** p < {s.alpha}.",
        f"- Groups under {s.min_n} people or {s.min_share:.0%} of the data (*small sample*) and missing values "
        "(*unknown category*) are reported, but never used as the reference and never escalated to ❌.",
        "- An audit measures outcomes, not intent. A clean result is evidence, not proof, of fairness.",
    ]
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- #
# HTML


def _html_table(d: Dimension, labels: bool) -> str:
    th = "<th>Group</th><th>n</th><th>Rate</th><th>95% CI</th><th>Impact</th><th>p</th>"
    th += "<th>TPR</th><th>FPR</th>" if labels else ""
    rows = []
    for g in d.groups:
        note = "".join(f'<span class="note">{escape(n)}</span>' for n in g.notes)
        extra = f"<td>{_fmt(g.tpr, True)}</td><td>{_fmt(g.fpr, True)}</td>" if labels else ""
        rows.append(
            f'<tr><td>{escape(g.name)}{note}</td><td>{g.n:,}</td><td>{g.rate:.1%}</td>'
            f'<td class="dim">{g.ci[0]:.1%}–{g.ci[1]:.1%}</td><td><b>{_ir(g.impact_ratio)}</b></td>'
            f'<td>{_p(g.p_value)}</td>{extra}<td><span class="pill {g.status}">{g.status}</span></td></tr>'
        )
    return f'<table><thead><tr>{th}<th></th></tr></thead><tbody>{"".join(rows)}</tbody></table>'


def to_html(a: Audit) -> str:
    labels = _has_labels(a)
    flagged = sum(1 for _ in a.flagged)
    findings = "".join(
        f"<li>{escape(f).replace('**', '')}</li>" for f in _findings(a)
    )
    sections = []
    for d in a.dimensions:
        gaps = ""
        if d.tpr_gap is not None:
            gaps = f'<p class="dim">Equal-opportunity gap {d.tpr_gap:.1%} · FPR spread {_fmt(d.fpr_gap, True)}</p>'
        sections.append(
            f'<section><h2>{escape(d.name)} <span class="pill {d.status}">{d.status}</span></h2>'
            f'<div class="chart">{impact_chart(d, a.settings.impact_threshold)}</div>'
            f"{_html_table(d, labels)}{gaps}</section>"
        )
    card = lambda k, v: f'<div class="card"><div class="k">{k}</div><div class="v">{v}</div></div>'
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bias Audit · {escape(a.source or 'dataset')}</title>
<style>
:root{{--bg:#f6f7f9;--fg:#1f2933;--muted:#6b7785;--line:#e3e7ec;--card:#fff;
--ok:{COLORS['ok']};--warn:{COLORS['warn']};--fail:{COLORS['fail']}}}
@media (prefers-color-scheme:dark){{:root{{--bg:#11151a;--fg:#e6e9ed;--muted:#9aa5b1;--line:#2a3139;--card:#181d23}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 Inter,Segoe UI,Helvetica,Arial,sans-serif}}
main{{max-width:900px;margin:0 auto;padding:40px 16px 80px}}
h1{{font-size:26px;margin:0 0 4px}}h2{{font-size:18px;margin:0 0 14px;display:flex;gap:10px;align-items:center}}
.dim{{color:var(--muted)}}.verdict{{margin:18px 0 24px;padding:14px 18px;border-radius:10px;font-weight:600;
border-left:5px solid var(--{a.status});background:var(--card)}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin-bottom:24px}}
.card,section{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
.k{{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.04em}}.v{{font-size:22px;font-weight:650}}
section{{margin:18px 0;padding:20px}}.chart{{overflow-x:auto;margin-bottom:12px}}.chart svg{{max-width:100%;height:auto}}
table{{width:100%;border-collapse:collapse;font-size:14px;font-variant-numeric:tabular-nums}}
th{{text-align:left;font-size:12px;color:var(--muted);font-weight:600;border-bottom:1px solid var(--line);padding:6px 8px}}
td{{padding:7px 8px;border-bottom:1px solid var(--line)}}td.dim{{white-space:nowrap}}
.pill{{font-size:11px;font-weight:700;text-transform:uppercase;padding:2px 8px;border-radius:99px;color:#fff;background:var(--ok)}}
.pill.warn{{background:var(--warn)}}.pill.fail{{background:var(--fail)}}
.note{{margin-left:6px;font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:6px;padding:0 5px}}
ul{{padding-left:20px}}footer{{font-size:13px;color:var(--muted);margin-top:28px}}
@media (max-width:640px){{table{{display:block;overflow-x:auto}}}}
</style></head><body><main>
<h1>Bias audit</h1><div class="dim">{escape(a.source or 'dataset')} · generated {date.today().isoformat()} by equitas</div>
<div class="verdict">{VERDICT[a.status]}</div>
<div class="cards">{card('Decisions', f'{a.rows:,}')}{card('Overall selection', f'{a.overall_rate:.1%}')}
{card('Dimensions audited', len(a.dimensions))}{card('Groups flagged', flagged)}</div>
{f'<section><h2>Key findings</h2><ul>{findings}</ul></section>' if findings else ''}
{''.join(sections)}
<footer>Outcome rule: {escape(a.outcome_rule)}. Impact ratio = group selection rate ÷ reference group rate;
below {a.settings.impact_threshold:.2f} fails the four-fifths rule. <b>fail</b> requires the gap to also be statistically
significant (p &lt; {a.settings.alpha}). Small (&lt;{a.settings.min_n} or &lt;{a.settings.min_share:.0%}) and unknown groups are shown faded
and never escalated. An audit measures outcomes, not intent.</footer>
</main></body></html>
"""


def to_json(a: Audit) -> str:
    return json.dumps(a.to_dict(), indent=2)
