"""Render scan and diff results as terminal text, Markdown, JSON, or HTML."""
from __future__ import annotations

import html
import json

from .diff import Diff
from .rules import GOOD, HIGH, LOW, MEDIUM
from .scan import Finding, Report

ICON = {HIGH: "▲", MEDIUM: "■", LOW: "●", GOOD: "✓"}
LABEL = {HIGH: "HIGH", MEDIUM: "MED ", LOW: "LOW ", GOOD: "GOOD"}
ANSI = {HIGH: "31", MEDIUM: "33", LOW: "36", GOOD: "32", "dim": "2", "bold": "1"}
KIND = {
    "new-risk": "NEW RISK", "reworded-risk": "REWORDED", "lost-protection": "LOST PROTECTION",
    "removed-risk": "RISK REMOVED", "new-protection": "NEW PROTECTION",
}
MAX_QUOTES = 2
QUOTE_LEN = 160


def _n(count: int, word: str) -> str:
    return f"{count} {word}" + ("" if count == 1 else "s")


def _clip(text: str, n: int = QUOTE_LEN) -> str:
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


class _Paint:
    def __init__(self, on: bool):
        self.on = on

    def __call__(self, text: str, style: str) -> str:
        return f"\033[{ANSI[style]}m{text}\033[0m" if self.on else text


# --- Plain text ---------------------------------------------------------------
def _text_finding(f: Finding, p: _Paint, quotes=None) -> list[str]:
    sev = f.rule.severity
    quotes = f.clauses if quotes is None else quotes
    lines = [f"  {p(ICON[sev] + ' ' + LABEL[sev], sev)}  {p(f.rule.title, 'bold')}",
             f"          {p(f.rule.why, 'dim')}"]
    for c in quotes[:MAX_QUOTES]:
        lines.append(f"          L{c.line:<4} “{_clip(c.text)}”")
    if len(quotes) > MAX_QUOTES:
        lines.append(p(f"          … and {len(quotes) - MAX_QUOTES} more", "dim"))
    return lines


def text(r: Report, color: bool = False) -> str:
    p = _Paint(color)
    tone = HIGH if r.grade in "DF" else MEDIUM if r.grade == "C" else GOOD
    out = [
        "",
        f"  {p('fineprint', 'bold')} · {r.source}",
        f"  Grade {p(r.grade, tone)}  ({r.score}/100) · {_n(r.n_clauses, 'clause')} read · "
        f"{_n(len(r.risks), 'risk')} · {_n(len(r.protections), 'protection')}",
        "",
    ]
    if not r.findings:
        out.append("  No flagged clauses. Still read the full text: absence of a match is not a guarantee.")
    for f in r.risks + r.protections:
        out += _text_finding(f, p) + [""]
    return "\n".join(out)


def diff_text(d: Diff, color: bool = False) -> str:
    p = _Paint(color)
    arrow = "▼" if d.delta < 0 else "▲" if d.delta > 0 else "="
    out = ["", f"  {p('fineprint diff', 'bold')} · {d.old.source} → {d.new.source}",
           f"  Grade {d.old.grade} → {d.new.grade}  ({d.old.score} → {d.new.score}, {arrow} {abs(d.delta)})", ""]
    if not d.changes:
        out.append("  No changes in flagged clauses.")
    for c in d.changes:
        sev = c.finding.rule.severity
        style = GOOD if c in d.better else MEDIUM if c in d.reworded else HIGH
        out.append(f"  {p(KIND[c.kind].ljust(15), style)} {p(ICON[sev], sev)} {p(c.finding.rule.title, 'bold')}")
        for cl in c.new_clauses[:MAX_QUOTES]:
            out.append(f"                  L{cl.line:<4} “{_clip(cl.text)}”")
        out.append("")
    return "\n".join(out)


# --- JSON ---------------------------------------------------------------------
def _finding_dict(f: Finding) -> dict:
    return {"id": f.rule.id, "severity": f.rule.severity, "title": f.rule.title, "why": f.rule.why,
            "evidence": [{"line": c.line, "text": c.text} for c in f.clauses]}


def as_json(r: Report) -> str:
    return json.dumps({"source": r.source, "score": r.score, "grade": r.grade, "clauses": r.n_clauses,
                       "findings": [_finding_dict(f) for f in r.findings]}, indent=2, ensure_ascii=False)


def diff_json(d: Diff) -> str:
    return json.dumps({
        "old": {"source": d.old.source, "score": d.old.score, "grade": d.old.grade},
        "new": {"source": d.new.source, "score": d.new.score, "grade": d.new.grade},
        "changes": [{"kind": c.kind, **_finding_dict(c.finding),
                     "evidence": [{"line": x.line, "text": x.text} for x in c.new_clauses]} for c in d.changes],
    }, indent=2, ensure_ascii=False)


# --- Markdown -----------------------------------------------------------------
def markdown(r: Report) -> str:
    out = [f"# fineprint report: `{r.source}`", "",
           f"**Grade {r.grade}** · {r.score}/100 · {_n(r.n_clauses, 'clause')} · "
           f"{_n(len(r.risks), 'risk')} · {_n(len(r.protections), 'protection')}", "",
           "| | Severity | Finding | Evidence |", "|---|---|---|---|"]
    for f in r.risks + r.protections:
        c = f.clauses[0]
        more = f" (+{len(f.clauses) - 1} more)" if len(f.clauses) > 1 else ""
        out.append(f"| {ICON[f.rule.severity]} | {f.rule.severity} | **{f.rule.title}**<br>{f.rule.why} "
                   f"| L{c.line}: “{_clip(c.text, 120)}”{more} |")
    return "\n".join(out) + "\n"


def diff_markdown(d: Diff) -> str:
    out = [f"# fineprint diff: `{d.old.source}` → `{d.new.source}`", "",
           f"**Grade {d.old.grade} → {d.new.grade}** ({d.old.score} → {d.new.score})", "",
           "| Change | Finding | New wording |", "|---|---|---|"]
    for c in d.changes:
        quote = "<br>".join(f"L{x.line}: “{_clip(x.text, 120)}”" for x in c.new_clauses[:MAX_QUOTES]) or "n/a"
        out.append(f"| {KIND[c.kind]} | {ICON[c.finding.rule.severity]} **{c.finding.rule.title}** | {quote} |")
    return "\n".join(out) + "\n"


# --- HTML (self-contained, light/dark) ----------------------------------------
_CSS = """
:root{--bg:#fbfaf7;--card:#fff;--ink:#1d1d1f;--mute:#6b6b70;--line:#e7e5df;--high:#c4372b;--medium:#b7791f;--low:#2b7a99;--good:#2f855a}
@media (prefers-color-scheme:dark){:root{--bg:#141416;--card:#1d1d20;--ink:#ececee;--mute:#9a9aa1;--line:#2c2c31;--high:#ef6b5f;--medium:#e3a743;--low:#5fb4d4;--good:#5ec48e}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:860px;margin:0 auto;padding:40px 16px 64px}
header{display:flex;gap:24px;align-items:center;margin-bottom:28px;flex-wrap:wrap}
.grade{width:88px;height:88px;border-radius:20px;display:grid;place-items:center;font-size:44px;font-weight:700;color:#fff;flex:none}
h1{margin:0 0 4px;font-size:22px;letter-spacing:-.01em}.sub{color:var(--mute);margin:0}
.bar{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}.pill{border:1px solid var(--line);border-radius:999px;padding:2px 10px;font-size:13px;color:var(--mute)}
h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:var(--mute);margin:32px 0 12px}
.card{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--c);border-radius:12px;padding:14px 18px;margin-bottom:12px}
.card h3{margin:0;font-size:16px;display:flex;gap:10px;align-items:baseline}
.tag{font-size:11px;font-weight:700;letter-spacing:.06em;color:var(--c);text-transform:uppercase}
.why{color:var(--mute);margin:4px 0 8px}
blockquote{margin:6px 0 0;padding:6px 12px;border-radius:8px;background:color-mix(in srgb,var(--c) 7%,transparent);font-size:14px}
blockquote b{color:var(--mute);font-weight:600;margin-right:6px;font-variant-numeric:tabular-nums}
footer{margin-top:40px;color:var(--mute);font-size:13px}
"""


def _card(f: Finding, label: str | None = None, quotes=None) -> str:
    sev = f.rule.severity
    quotes = f.clauses if quotes is None else quotes
    q = "".join(f"<blockquote><b>L{c.line}</b>{html.escape(_clip(c.text, 260))}</blockquote>" for c in quotes[:3])
    return (f'<div class="card" style="--c:var(--{sev})"><h3><span class="tag">{label or sev}</span>'
            f"{html.escape(f.rule.title)}</h3><p class=why>{html.escape(f.rule.why)}</p>{q}</div>")


def _page(title: str, grade: str, head: str, pills: list[str], body: str) -> str:
    color = {"A": "--good", "B": "--good", "C": "--medium", "D": "--high", "F": "--high"}[grade]
    pills_html = "".join(f"<span class=pill>{html.escape(p)}</span>" for p in pills)
    return (f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>{html.escape(title)}</title><style>{_CSS}</style><main><header>"
            f"<div class=grade style='background:var({color})'>{grade}</div><div><h1>{head}</h1>"
            f"<div class=bar>{pills_html}</div></div></header>{body}"
            "<footer>Generated by fineprint: an explainable aid, not legal advice. "
            "Always read the clauses quoted above in full.</footer></main></html>")


def as_html(r: Report) -> str:
    body = ""
    if r.risks:
        body += "<h2>Risks</h2>" + "".join(_card(f) for f in r.risks)
    if r.protections:
        body += "<h2>Protections</h2>" + "".join(_card(f) for f in r.protections)
    return _page("fineprint report", r.grade, html.escape(r.source),
                 [f"{r.score}/100", f"{_n(len(r.risks), 'risk')}", f"{_n(len(r.protections), 'protection')}",
                  f"{_n(r.n_clauses, 'clause')} read"], body)


def diff_html(d: Diff) -> str:
    sections = [("Got worse", d.worse), ("Reworded: worth a look", d.reworded), ("Got better", d.better)]
    body = "".join(f"<h2>{t}</h2>" + "".join(_card(c.finding, KIND[c.kind], c.new_clauses) for c in cs)
                   for t, cs in sections if cs)
    head = f"{html.escape(d.old.source)} → {html.escape(d.new.source)}"
    return _page("fineprint diff", d.new.grade, head,
                 [f"Grade {d.old.grade} → {d.new.grade}", f"{d.old.score} → {d.new.score}",
                  f"{len(d.worse)} worse", f"{len(d.better)} better"], body)
