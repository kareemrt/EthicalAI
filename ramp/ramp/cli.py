"""Command line: `ramp PATH_OR_URL ... [--format text|json|md|html] [--fail-on error]`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .report import FORMATS
from .rules import RULES
from .scan import scan


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="ramp", description="Find WCAG 2.2 accessibility barriers in HTML files, folders or URLs.")
    ap.add_argument("targets", nargs="*", help="HTML files, directories, or http(s) URLs")
    ap.add_argument("-f", "--format", choices=FORMATS, default="text")
    ap.add_argument("-o", "--output", help="write the report to a file instead of stdout")
    ap.add_argument("--fail-on", choices=["error", "warning", "never"], default="error",
                    help="exit 1 when findings at this level exist (default: error)")
    ap.add_argument("--min-score", type=int, default=0, help="also exit 1 if any page scores below this")
    ap.add_argument("--only", help="comma-separated rule ids to run")
    ap.add_argument("--skip", help="comma-separated rule ids to skip")
    ap.add_argument("--rules", action="store_true", help="list rules and exit")
    ap.add_argument("--version", action="version", version=f"ramp {__version__}")
    a = ap.parse_args(argv)

    if a.rules:
        for r in RULES:
            print(f"{r.id:<15} {r.severity:<8} WCAG {r.wcag:<6} {r.title}")
        return 0
    if not a.targets:
        ap.error("give at least one file, folder or URL")

    split = lambda s: {x.strip() for x in s.split(",") if x.strip()} if s else None  # noqa: E731
    results = scan(a.targets, only=split(a.only), skip=split(a.skip))
    if not results:
        print("ramp: no HTML files found", file=sys.stderr)
        return 2

    render = FORMATS[a.format]
    out = render(results, color=False) if a.format == "text" and a.output else render(results)
    if a.output:
        Path(a.output).write_text(out, encoding="utf-8")
        print(f"ramp: wrote {a.output}", file=sys.stderr)
    else:
        print(out)

    failing = {"error": {"error"}, "warning": {"error", "warning"}, "never": set()}[a.fail_on]
    bad = any(f.severity in failing for p in results for f in p.findings)
    low = any(p.score < a.min_score for p in results if not p.error)
    broken = any(p.error for p in results)
    return 1 if (bad or low or broken) else 0
