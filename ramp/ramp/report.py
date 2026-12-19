"""Render results as terminal text, Markdown, JSON or a self-contained HTML page."""
from __future__ import annotations

import html
import json
import os
import sys
from collections import Counter

from . import __version__
from .rules import RULES
from .scan import PageResult

TITLES = {r.id: r.title for r in RULES}
WHO = {r.id: r.who for r in RULES}


def _ansi(enabled: bool):
    def c(code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if enabled else s
    return c


def text(results: list[PageResult], color: bool | None = None) -> str:
    if color is None:
        color = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    c = _ansi(color)
    out: list[str] = []
    for page in results:
        if page.error:
            out.append(f"{c('1', page.source)}  {c('31', 'could not scan: ' + page.error)}\n")
            continue
        grade = c("32" if page.score >= 90 else "33" if page.score >= 60 else "31", f"{page.score}/100")
        out.append(f"{c('1', page.source)}  {grade}  "
                   f"{page.errors} error(s), {page.warnings} warning(s)")
        for f in page.findings:
            tag = c("31", "error  ") if f.severity == "error" else c("33", "warning")
            out.append(f"  {c('2', f'L{f.line:<4}')} {tag} {c('1', f.rule)} "
                       f"{c('2', '[WCAG ' + f.wcag + ']')}")
            out.append(f"         {f.message}")
            out.append(f"         {c('2', f.snippet)}")
            out.append(f"         {c('36', 'fix:')} {f.fix}")
        out.append("")
    total = sum(len(p.findings) for p in results)
    out.append(c("1", f"{len(results)} page(s), {total} finding(s)") +
               ("" if total else "  " + c("32", "no detectable barriers")))
    return "\n".join(out)


def as_json(results: list[PageResult]) -> str:
    return json.dumps({
        "tool": "ramp", "version": __version__, "standard": "WCAG 2.2",
        "pages": [{"source": p.source, "score": p.score, "error": p.error or None,
                   "errors": p.errors, "warnings": p.warnings,
                   "findings": [f.as_dict() for f in p.findings]} for p in results],
    }, indent=2)


def markdown(results: list[PageResult]) -> str:
    out = ["# Accessibility report", "",
           "| Page | Score | Errors | Warnings |", "|---|---:|---:|---:|"]
    for p in results:
        out.append(f"| `{p.source}` | {p.score if not p.error else '–'} | {p.errors} | {p.warnings} |")
    for p in sorted(results, key=lambda r: r.score):
        if not p.findings:
            continue
        out += ["", f"## `{p.source}`", "", "| Line | Severity | Rule | WCAG | Problem | Fix |",
                "|---:|---|---|---|---|---|"]
        for f in p.findings:
            row = [str(f.line), f.severity, f"`{f.rule}`", f.wcag, f.message, f.fix]
            out.append("| " + " | ".join(s.replace("|", "\\|") for s in row) + " |")
    return "\n".join(out) + "\n"


CSS = """
:root{--bg:#fbfaf7;--fg:#1d1d1f;--muted:#5f6368;--line:#e4e1da;--card:#fff;
--err:#b3261e;--errbg:#fbe9e7;--warn:#8a5a00;--warnbg:#fdf3dc;--ok:#1e6b3a;--accent:#2d4bd1}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#141416;--fg:#ececf1;
--muted:#a1a1aa;--line:#2c2c31;--card:#1c1c20;--err:#ff8a80;--errbg:#3a1d1b;--warn:#f5c26b;
--warnbg:#332713;--ok:#7bd88f;--accent:#9db0ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);
font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:920px;margin:0 auto;padding:40px 16px 64px}
h1{font-size:28px;margin:0 0 4px;letter-spacing:-.02em}.sub{color:var(--muted);margin:0 0 28px}
.page{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px 22px;margin:0 0 20px}
.head{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.score{font-size:34px;font-weight:700;font-variant-numeric:tabular-nums;min-width:84px}
.src{font-weight:600;word-break:break-all}.counts{color:var(--muted);font-size:14px}
.bars{display:flex;flex-wrap:wrap;gap:6px;margin:14px 0 6px}
.chip{font-size:12.5px;padding:3px 9px;border-radius:999px;background:var(--bg);border:1px solid var(--line)}
.f{border-top:1px solid var(--line);padding:14px 0 4px}
.f .top{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}
.sev{font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;padding:2px 8px;border-radius:6px}
.error .sev{color:var(--err);background:var(--errbg)}.warning .sev{color:var(--warn);background:var(--warnbg)}
.rule{font-weight:600}.meta{color:var(--muted);font-size:13px}
code{font:12.5px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace;background:var(--bg);
border:1px solid var(--line);border-radius:6px;padding:2px 6px;display:inline-block;max-width:100%;overflow-x:auto}
.fix{margin:6px 0 0}.fix b{color:var(--ok)}.who{color:var(--muted);font-size:13px;margin:4px 0 0}
.clean{color:var(--ok);font-weight:600;margin:10px 0 0}
"""


def as_html(results: list[PageResult]) -> str:
    e = html.escape
    pages = []
    for p in sorted(results, key=lambda r: r.score):  # worst first
        col = "var(--ok)" if p.score >= 90 else "var(--warn)" if p.score >= 60 else "var(--err)"
        counts = Counter(f.rule for f in p.findings)
        chips = "".join(f'<span class="chip">{e(TITLES[r])} · {n}</span>' for r, n in counts.most_common())
        items = "".join(f"""
<div class="f {f.severity}"><div class="top"><span class="sev">{f.severity}</span>
<span class="rule">{e(TITLES[f.rule])}</span><span class="meta">line {f.line} · WCAG {f.wcag} · {f.rule}</span></div>
<p style="margin:6px 0">{e(f.message)}</p><code>{e(f.snippet)}</code>
<p class="fix"><b>Fix</b> {e(f.fix)}</p><p class="who">Affects: {e(f.who)}</p></div>""" for f in p.findings)
        body = (f'<p class="clean">Could not scan: {e(p.error)}</p>' if p.error else
                items or '<p class="clean">No detectable barriers. Now test with a keyboard and a screen reader.</p>')
        pages.append(f"""<section class="page"><div class="head">
<div class="score" style="color:{col}">{p.score if not p.error else '–'}</div>
<div><div class="src">{e(p.source)}</div><div class="counts">{p.errors} errors · {p.warnings} warnings</div></div></div>
<div class="bars">{chips}</div>{body}</section>""")
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Accessibility report</title>
<style>{CSS}</style></head><body><main><h1>Accessibility report</h1>
<p class="sub">ramp {__version__} · WCAG 2.2 A/AA static checks · {len(results)} page(s)</p>
{''.join(pages)}</main></body></html>"""


FORMATS = {"text": text, "json": as_json, "md": markdown, "html": as_html}
