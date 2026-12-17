"""Command line: invite [FILES…] [--format …] [--fix] [--min-score N]"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, report
from .checks import analyze, fix


def _read(name: str) -> str:
    return sys.stdin.read() if name == "-" else Path(name).read_text(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="invite",
        description="Find wording in job ads that quietly turns people away — and fix it.")
    p.add_argument("files", nargs="*", default=["-"], help="job ads (.txt, .md, .html); '-' = stdin")
    p.add_argument("-f", "--format", choices=["text", "md", "json", "html"], default="text")
    p.add_argument("-o", "--output", help="write to this file instead of stdout")
    p.add_argument("--fix", action="store_true", help="print the ad with safe automatic fixes applied")
    p.add_argument("--min-score", type=int, metavar="N",
                   help="exit 1 if any ad scores below N (for CI / ATS pipelines)")
    p.add_argument("--version", action="version", version=f"invite {__version__}")
    a = p.parse_args(argv)

    try:
        reports = [analyze(_read(f), "stdin" if f == "-" else Path(f).name) for f in a.files]
    except (OSError, UnicodeDecodeError) as e:
        print(f"invite: {e}", file=sys.stderr)
        return 2

    if a.fix:
        out = "".join(fix(r) for r in reports)
    elif a.format == "json":
        out = report.to_json(reports)
    elif a.format == "html":
        if len(reports) > 1:
            print("invite: --format html takes one file at a time", file=sys.stderr)
            return 2
        out = report.html(reports[0])
    elif a.format == "md":
        out = "\n".join(map(report.markdown, reports))
    else:
        out = "\n\n".join(report.text(r, color=None if not a.output else False) for r in reports)

    if a.output:
        Path(a.output).write_text(out if out.endswith("\n") else out + "\n", encoding="utf-8")
    else:
        print(out, end="" if out.endswith("\n") else "\n")

    if a.min_score is not None and any(r.score < a.min_score for r in reports):
        return 1
    return 0
