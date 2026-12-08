"""Render a Report as terminal text, Markdown, JSON, or a self-contained HTML page."""

import html
import json
from datetime import date

STATUS_LABEL = {"reference": "reference", "ok": "ok", "adverse": "ADVERSE", "excluded": "excluded (<min share)"}


def _pct(x):
    return "—" if x is None else f"{x:.1%}"


def _p(p):
    if p is None:
        return "—"
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def _headline(report):
    rate = report.selected / report.total if report.total else 0
    what = "scored above median" if report.mode == "score" else "selected"
    return f"{report.total:,} decisions · {report.selected:,} {what} ({rate:.1%})"


def _verdict(report):
    if report.passed:
        return "No adverse impact detected at the configured threshold."
    n, sig = len(report.flagged), len(report.significant)
    return (f"Adverse impact detected for {n} group{'s' if n != 1 else ''} "
            f"({sig} statistically significant).")


# ── terminal ────────────────────────────────────────────────────────────────

def to_text(report, color=False):
    red, green, dim, bold, reset = ("\033[31m", "\033[32m", "\033[2m", "\033[1m", "\033[0m") if color else ("",) * 5
    width = 20
    out = [f"{bold}Parity bias audit{reset}  {dim}{_headline(report)}{reset}", ""]

    for a in report.audits:
        name_w = max([len("group")] + [len(g.group) for g in a.groups])
        out.append(f"{bold}{a.attribute}{reset}" + (f"  {dim}({a.unknown:,} unknown){reset}" if a.unknown else ""))
        out.append(f"{dim}  {'group':<{name_w}}  {'n':>6}  {'rate':>6}  {'impact ratio':<{width + 6}}  {'p':>6}  status{reset}")
        for g in a.groups:
            status = a.status(g)
            filled = round(min(g.impact_ratio, 1.0) * width)
            tick = round(a.threshold * width)
            bar = "".join("█" if i < filled else ("┊" if i == tick else "·") for i in range(width))
            hue = red if status == "adverse" else (dim if status == "excluded" else green)
            sig = "*" if a.significant(g) else " "
            out.append(
                f"  {g.group:<{name_w}}  {g.n:>6,}  {g.rate:>6.1%}  {hue}{bar}{reset} {g.impact_ratio:4.2f}  "
                f"{_p(g.p_value):>6}{sig} {hue}{STATUS_LABEL[status]}{reset}"
            )
        out.append("")

    hue = green if report.passed else red
    out.append(f"{hue}{bold}{_verdict(report)}{reset}")
    out.append(f"{dim}Threshold {report.audits[0].threshold if report.audits else 0.8:.2f} (four-fifths rule) · * p < "
               f"{report.audits[0].alpha if report.audits else 0.05} vs reference group · ┊ marks the threshold{reset}")
    return "\n".join(out)


# ── markdown ────────────────────────────────────────────────────────────────

def to_markdown(report):
    out = [f"# Bias audit report", "", f"_{_headline(report)} · generated {date.today().isoformat()}_", "",
           f"**{_verdict(report)}**", ""]
    for a in report.audits:
        out += [f"## {a.attribute}", ""]
        if a.unknown:
            out += [f"{a.unknown:,} records had an unknown category and are not included below.", ""]
        cols = ["Group", "n", "Selection rate (95% CI)", "Impact ratio", "p-value", "Status"]
        if report.has_labels:
            cols[5:5] = ["TPR", "FPR"]
        out += ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
        for g in a.groups:
            row = [g.group, f"{g.n:,}", f"{g.rate:.1%} ({g.ci[0]:.1%}–{g.ci[1]:.1%})", f"{g.impact_ratio:.2f}",
                   _p(g.p_value) + (" *" if a.significant(g) else ""), STATUS_LABEL[a.status(g)]]
            if report.has_labels:
                row[5:5] = [_pct(g.tpr), _pct(g.fpr)]
            out.append("| " + " | ".join(row) + " |")
        out.append("")
    out += ["---", "", _METHOD_MD]
    return "\n".join(out)


_METHOD_MD = """**Method.** Selection rate = selected ÷ total per group. Impact ratio = group rate ÷ the highest
group rate (the reference). Ratios below the threshold (default 0.80, the EEOC four-fifths rule) are
flagged as adverse impact. p-values compare each group with the reference using a two-proportion
z-test, or Fisher's exact test when expected counts are small; `*` marks p < alpha. Groups below the
minimum share of records are shown but not flagged. TPR / FPR (when labels are given) show whether the
system's errors fall unequally across groups.

**Limitations.** An audit describes outcomes; it does not prove or rule out discrimination. Small
samples, proxy variables, and historical bias in the ground-truth labels all need human judgement."""


# ── json ────────────────────────────────────────────────────────────────────

def to_dict(report):
    return {
        "total": report.total,
        "selected": report.selected,
        "mode": report.mode,
        "passed": report.passed,
        "audits": [
            {
                "attribute": a.attribute,
                "reference": a.reference,
                "unknown": a.unknown,
                "threshold": a.threshold,
                "alpha": a.alpha,
                "groups": [
                    {
                        "group": g.group, "n": g.n, "selected": g.selected, "share": round(g.share, 4),
                        "rate": round(g.rate, 4), "ci95": [round(g.ci[0], 4), round(g.ci[1], 4)],
                        "impact_ratio": round(g.impact_ratio, 4),
                        "p_value": None if g.p_value is None else round(g.p_value, 6), "test": g.test,
                        "status": a.status(g), "significant": a.significant(g),
                        "tpr": g.tpr, "fpr": g.fpr,
                    }
                    for g in a.groups
                ],
            }
            for a in report.audits
        ],
    }


def to_json(report):
    return json.dumps(to_dict(report), indent=2, ensure_ascii=False)


# ── html ────────────────────────────────────────────────────────────────────

def _bars_svg(a):
    """Horizontal impact-ratio bars with a dashed threshold line. Pure inline SVG."""
    label_w, bar_w, row_h, pad = 170, 420, 30, 8
    h = len(a.groups) * row_h + 28
    x = lambda v: label_w + min(v, 1.2) / 1.2 * bar_w
    parts = [f'<svg viewBox="0 0 {label_w + bar_w + 60} {h}" role="img" '
             f'aria-label="Impact ratio by group for {html.escape(a.attribute)}">',
             f'<line x1="{x(1):.1f}" x2="{x(1):.1f}" y1="2" y2="{h - 22}" class="one"/>']
    for i, g in enumerate(a.groups):
        y = i * row_h + pad
        cls = a.status(g)
        parts.append(f'<text x="{label_w - 10}" y="{y + 15}" text-anchor="end" class="lbl">{html.escape(g.group)}</text>')
        parts.append(f'<rect x="{label_w}" y="{y + 3}" width="{x(g.impact_ratio) - label_w:.1f}" height="16" rx="3" class="bar {cls}"/>')
        parts.append(f'<text x="{x(g.impact_ratio) + 6:.1f}" y="{y + 15}" class="val">{g.impact_ratio:.2f}</text>')
    tx = x(a.threshold)
    parts.append(f'<line x1="{tx:.1f}" x2="{tx:.1f}" y1="2" y2="{h - 22}" class="thr"/>')
    parts.append(f'<text x="{tx:.1f}" y="{h - 6}" text-anchor="middle" class="axis">{a.threshold:.2f} threshold</text>')
    parts.append("</svg>")
    return "".join(parts)


def to_html(report, title="Bias audit report"):
    e = html.escape
    sections = []
    for a in report.audits:
        head = "<th>Group</th><th>n</th><th>Rate (95% CI)</th><th>Impact ratio</th>"
        head += "<th>TPR</th><th>FPR</th>" if report.has_labels else ""
        head += "<th>p-value</th><th>Status</th>"
        rows = []
        for g in a.groups:
            s = a.status(g)
            cells = (f"<td>{e(g.group)}</td><td>{g.n:,}</td>"
                     f"<td>{g.rate:.1%} <span class=muted>({g.ci[0]:.1%}–{g.ci[1]:.1%})</span></td>"
                     f"<td>{g.impact_ratio:.2f}</td>")
            if report.has_labels:
                cells += f"<td>{_pct(g.tpr)}</td><td>{_pct(g.fpr)}</td>"
            cells += (f"<td>{_p(g.p_value)}{' <b title=significant>*</b>' if a.significant(g) else ''}</td>"
                      f"<td><span class='pill {s}'>{STATUS_LABEL[s]}</span></td>")
            rows.append(f"<tr>{cells}</tr>")
        unknown = f"<p class=muted>{a.unknown:,} records with unknown category excluded.</p>" if a.unknown else ""
        sections.append(
            f"<section><h2>{e(a.attribute)}</h2>{unknown}<div class=chart>{_bars_svg(a)}</div>"
            f"<div class=scroll><table><thead><tr>{head}</tr></thead><tbody>{''.join(rows)}</tbody></table></div></section>"
        )

    rate = report.selected / report.total if report.total else 0
    worst = min((a.min_ratio for a in report.audits), default=1.0)
    verdict_cls = "pass" if report.passed else "fail"
    method = e(_METHOD_MD).replace("**", "").replace("`", "").replace("\n\n", "</p><p>")
    return _HTML.format(
        title=e(title), date=date.today().isoformat(), verdict_cls=verdict_cls, verdict=e(_verdict(report)),
        total=f"{report.total:,}", rate=f"{rate:.1%}", worst=f"{worst:.2f}", flagged=len(report.flagged),
        what="Scored above median" if report.mode == "score" else "Selection rate",
        sections="".join(sections), method=method,
    )


_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>
:root{{--bg:#fafaf9;--card:#fff;--ink:#1c1917;--muted:#78716c;--line:#e7e5e4;--ok:#15803d;--bad:#c2410c;--ref:#2563eb;--ex:#a8a29e}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0c0a09;--card:#1c1917;--ink:#f5f5f4;--muted:#a8a29e;--line:#292524;--ok:#4ade80;--bad:#fb923c;--ref:#60a5fa;--ex:#57534e}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:920px;margin:0 auto;padding:40px 16px 64px}}h1{{font-size:28px;margin:0 0 4px;letter-spacing:-.02em}}
h2{{font-size:18px;margin:0 0 12px}}.muted{{color:var(--muted)}}
.verdict{{margin:24px 0;padding:16px 20px;border-radius:12px;font-weight:600;border:1px solid}}
.verdict.pass{{color:var(--ok);border-color:var(--ok)}}.verdict.fail{{color:var(--bad);border-color:var(--bad)}}
.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin-bottom:24px}}
.tile{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px 16px}}
.tile b{{display:block;font-size:24px;font-variant-numeric:tabular-nums}}.tile span{{color:var(--muted);font-size:13px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:16px}}
.chart svg{{width:100%;height:auto;display:block;margin-bottom:12px}}
.lbl,.val,.axis{{font-size:12px;fill:var(--ink)}}.axis{{fill:var(--muted)}}
.bar.ok{{fill:var(--ok)}}.bar.adverse{{fill:var(--bad)}}.bar.reference{{fill:var(--ref)}}.bar.excluded{{fill:var(--ex)}}
.thr{{stroke:var(--bad);stroke-dasharray:4 3;stroke-width:1.5}}.one{{stroke:var(--line);stroke-width:1}}
.scroll{{overflow-x:auto}}table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums;font-size:14px}}
th,td{{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);white-space:nowrap}}th{{color:var(--muted);font-weight:500}}
.pill{{font-size:12px;padding:2px 8px;border-radius:99px;border:1px solid currentColor}}
.pill.ok{{color:var(--ok)}}.pill.adverse{{color:var(--bad);font-weight:600}}.pill.reference{{color:var(--ref)}}.pill.excluded{{color:var(--muted)}}
footer{{color:var(--muted);font-size:13px}}footer p{{margin:0 0 10px}}
</style></head><body><main>
<h1>{title}</h1><div class=muted>Generated by Parity · {date}</div>
<div class="verdict {verdict_cls}">{verdict}</div>
<div class=tiles>
<div class=tile><b>{total}</b><span>Decisions audited</span></div>
<div class=tile><b>{rate}</b><span>{what}</span></div>
<div class=tile><b>{worst}</b><span>Lowest impact ratio</span></div>
<div class=tile><b>{flagged}</b><span>Groups flagged</span></div>
</div>
{sections}
<footer><p>{method}</p></footer>
</main></body></html>
"""
