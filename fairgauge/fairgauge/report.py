"""Turn an Audit into something people (or CI pipelines) can read."""

from __future__ import annotations

import json
from dataclasses import asdict
from html import escape

from . import __version__
from .metrics import ADVERSE, EXCLUDED, OK, REFERENCE, WATCH, Audit, GroupStat
from .svg import chart

ICON = {ADVERSE: "▲ adverse", WATCH: "△ watch", OK: "ok", REFERENCE: "reference", EXCLUDED: "too small"}

MEANING = {
    ADVERSE: ("Adverse impact found",
              "At least one group is selected at less than {t:.0%} of the rate of the most-selected "
              "group, and the gap is unlikely to be chance (p < {a}). Investigate before relying on "
              "this system for decisions about people."),
    WATCH: ("Worth watching",
            "Some groups fall below the {t:.0%} threshold, but the samples are too small to rule out "
            "chance. Collect more data or review those decisions by hand."),
    OK: ("No adverse impact detected",
         "Every compared group is selected at {t:.0%} or more of the top group's rate. This is a "
         "necessary, not sufficient, sign of fairness: it says nothing about why people were "
         "selected, or about groups not in the data."),
}

CAVEAT = ("FairGauge is a screening tool, not a legal opinion. The four-fifths rule is a rule of "
          "thumb; a passing result does not prove a system is fair, and a failing one does not "
          "prove intent. Pair it with domain review and, where the law requires, an independent auditor.")


def _pct(x):
    return "—" if x is None else f"{x:.1%}"


def _num(x, fmt=".2f"):
    return "—" if x is None else format(x, fmt)


def _p(x):
    return "—" if x is None else ("<0.001" if x < 0.001 else f"{x:.3f}")


def _columns(audit: Audit) -> list[tuple[str, callable]]:
    cols = [("Group", lambda g: g.name), ("n", lambda g: f"{g.n:,}"),
            ("Selected", lambda g: f"{g.selected:,}"), ("Rate", lambda g: _pct(g.rate)),
            ("95% CI", lambda g: f"{g.ci[0]:.0%}–{g.ci[1]:.0%}"),
            ("Impact ratio", lambda g: _num(g.impact_ratio)), ("p", lambda g: _p(g.p_value)),
            ("Status", lambda g: ICON[g.status])]
    if any(g.tpr is not None for d in audit.dimensions for g in d.groups):
        cols[-1:-1] = [("TPR", lambda g: _pct(g.tpr)), ("FPR", lambda g: _pct(g.fpr))]
    return cols


def _headline(audit: Audit) -> tuple[str, str]:
    title, body = MEANING[audit.verdict]
    return title, body.format(t=audit.threshold, a=audit.alpha)


def _summary(audit: Audit) -> str:
    return (f"{audit.total:,} decisions · overall selection rate {audit.overall_rate:.1%} · "
            f"{audit.count(ADVERSE)} adverse · {audit.count(WATCH)} watch")


# ── plain text ────────────────────────────────────────────────────────────────

def text(audit: Audit) -> str:
    title, body = _headline(audit)
    cols = _columns(audit)
    lines = [f"FairGauge audit · {_summary(audit)}", "", f"Verdict: {title.upper()}", f"  {body}", ""]
    for d in audit.dimensions:
        cells = [[h for h, _ in cols]] + [[f(g) for _, f in cols] for g in d.groups]
        widths = [max(len(r[i]) for r in cells) for i in range(len(cols))]
        lines.append(f"{d.name}" + (f"  (unknown/blank: {d.unknown})" if d.unknown else ""))
        for row in cells:
            lines.append("  " + "  ".join(c.ljust(w) if i == 0 else c.rjust(w)
                                          for i, (c, w) in enumerate(zip(row, widths))))
        lines.append("")
    lines += [f"Note: {n}" for n in audit.notes]
    return "\n".join(lines).rstrip() + "\n"


# ── markdown ──────────────────────────────────────────────────────────────────

def markdown(audit: Audit) -> str:
    title, body = _headline(audit)
    cols = _columns(audit)
    out = ["# FairGauge bias audit", "", f"**{title}.** {body}", "", f"_{_summary(audit)}_", ""]
    for d in audit.dimensions:
        out += [f"## {d.name}", ""]
        if d.unknown:
            out += [f"{d.unknown:,} records with an unknown or blank category were left out of the comparison.", ""]
        out.append("| " + " | ".join(h for h, _ in cols) + " |")
        out.append("|" + "|".join(":--" if i == 0 else "--:" for i in range(len(cols))) + "|")
        out += ["| " + " | ".join(f(g) for _, f in cols) + " |" for g in d.groups]
        out.append("")
    out += [f"> {n}" for n in audit.notes] + ["", f"<sub>{CAVEAT}</sub>", ""]
    return "\n".join(out)


# ── json ──────────────────────────────────────────────────────────────────────

def to_json(audit: Audit) -> str:
    payload = asdict(audit)
    payload["verdict"] = audit.verdict
    payload["tool"] = f"fairgauge {__version__}"
    return json.dumps(payload, indent=2, ensure_ascii=False)


# ── html ──────────────────────────────────────────────────────────────────────

CSS = """
:root{--bg:#fff;--fg:#1f2328;--muted:#59636e;--line:#d1d9e0;--card:#f6f8fa;
--ok:#1a7f37;--watch:#9a6700;--adverse:#cf222e}
@media (prefers-color-scheme:dark){:root{--bg:#0d1117;--fg:#e6edf3;--muted:#9198a1;
--line:#3d444d;--card:#151b23;--ok:#3fb950;--watch:#d29922;--adverse:#f85149}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 -apple-system,Segoe UI,Helvetica,Arial,sans-serif}
main{max-width:880px;margin:0 auto;padding:32px 16px 64px}
h1{font-size:26px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 8px}
.muted{color:var(--muted)}.card{background:var(--card);border:1px solid var(--line);
border-left:6px solid var(--c);border-radius:10px;padding:16px 20px;margin:20px 0}
.card b{color:var(--c);font-size:17px}.ok{--c:var(--ok)}.watch{--c:var(--watch)}.adverse{--c:var(--adverse)}
.wrap{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:14px;
font-variant-numeric:tabular-nums}th,td{padding:6px 10px;border-bottom:1px solid var(--line);
text-align:right;white-space:nowrap}th:first-child,td:first-child{text-align:left}
th{color:var(--muted);font-weight:600}tr.s-adverse td:last-child{color:var(--adverse);font-weight:600}
tr.s-watch td:last-child{color:var(--watch);font-weight:600}svg{max-width:100%;height:auto}
footer{margin-top:40px;font-size:13px;color:var(--muted)}
"""


def _row(g: GroupStat, cols) -> str:
    return f'<tr class="s-{g.status}">' + "".join(f"<td>{escape(f(g))}</td>" for _, f in cols) + "</tr>"


def html(audit: Audit, source: str = "") -> str:
    title, body = _headline(audit)
    cols = _columns(audit)
    parts = [f"<!doctype html><html lang=en><head><meta charset=utf-8>"
             f'<meta name=viewport content="width=device-width,initial-scale=1">'
             f"<title>Bias audit report</title><style>{CSS}</style></head><body><main>",
             "<h1>Bias audit report</h1>",
             f'<div class="muted">{escape(source)} · {escape(_summary(audit))}</div>',
             f'<div class="card {audit.verdict}"><b>{escape(title)}</b><p>{escape(body)}</p></div>',
             f'<div class="wrap">{chart(audit)}</div>']
    for d in audit.dimensions:
        parts.append(f"<h2>{escape(d.name)}</h2>")
        if d.unknown:
            parts.append(f'<p class="muted">{d.unknown:,} records with an unknown or blank category '
                         "were left out of the comparison.</p>")
        parts.append('<div class="wrap"><table><thead><tr>' +
                     "".join(f"<th>{escape(h)}</th>" for h, _ in cols) + "</tr></thead><tbody>" +
                     "".join(_row(g, cols) for g in d.groups) + "</tbody></table></div>")
    parts += [f'<p class="muted">{escape(n)}</p>' for n in audit.notes]
    parts.append(f"<footer>{escape(CAVEAT)}<br>Generated by fairgauge {__version__}.</footer>")
    parts.append("</main></body></html>")
    return "\n".join(parts)
