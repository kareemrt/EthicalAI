"""Command line: ``fineprint scan POLICY`` and ``fineprint diff OLD NEW``."""
from __future__ import annotations

import argparse
import sys

from . import __version__, report
from .diff import compare
from .rules import RULES, SEVERITIES
from .scan import load, scan

FORMATS = ("text", "md", "json", "html")
EXIT_FLAGGED = 2  # used with --fail-on so fineprint can gate CI or cron jobs


def _emit(out: str, path: str | None) -> None:
    if path:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(out)
        print(f"wrote {path}", file=sys.stderr)
    else:
        print(out)


def _over(threshold: str | None, severities: list[str]) -> bool:
    if not threshold:
        return False
    rank = {s: i for i, s in enumerate(SEVERITIES[:3])}  # high=0, medium=1, low=2
    return any(rank.get(s, 99) <= rank[threshold] for s in severities)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fineprint", description="Explainable, offline scanner for Terms of Service and privacy policies.")
    ap.add_argument("--version", action="version", version=f"fineprint {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("-f", "--format", choices=FORMATS, default="text")
        p.add_argument("-o", "--output", help="write to a file instead of stdout")
        p.add_argument("--fail-on", choices=SEVERITIES[:3], help=f"exit {EXIT_FLAGGED} if a risk at or above this severity is found (diff: newly found)")
        p.add_argument("--no-color", action="store_true")

    s = sub.add_parser("scan", help="scan one policy (file, URL, or - for stdin)")
    s.add_argument("source")
    common(s)
    d = sub.add_parser("diff", help="compare two versions of a policy")
    d.add_argument("old")
    d.add_argument("new")
    common(d)
    sub.add_parser("rules", help="list every rule and why it matters")

    a = ap.parse_args(argv)
    color = not getattr(a, "no_color", True) and not getattr(a, "output", None) and sys.stdout.isatty()

    if a.cmd == "rules":
        for r in RULES:
            print(f"{report.ICON[r.severity]} {r.severity:<6} {r.id:<26} {r.title}\n{'':36}{r.why}\n")
        return 0

    try:
        if a.cmd == "scan":
            r = scan(load(a.source), "stdin" if a.source == "-" else a.source)
            render = {"text": lambda: report.text(r, color), "md": lambda: report.markdown(r),
                      "json": lambda: report.as_json(r), "html": lambda: report.as_html(r)}
            flagged = [f.rule.severity for f in r.risks]
        else:
            res = compare(scan(load(a.old), a.old), scan(load(a.new), a.new))
            render = {"text": lambda: report.diff_text(res, color), "md": lambda: report.diff_markdown(res),
                      "json": lambda: report.diff_json(res), "html": lambda: report.diff_html(res)}
            flagged = [c.finding.rule.severity for c in res.worse]
    except (OSError, ValueError) as exc:
        print(f"fineprint: {exc}", file=sys.stderr)
        return 1

    _emit(render[a.format](), a.output)
    return EXIT_FLAGGED if _over(a.fail_on, flagged) else 0
