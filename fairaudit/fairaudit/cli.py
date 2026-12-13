"""Command-line entry point:  python -m fairaudit data.csv --outcome hired --by sex race"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, report
from .data import load
from .metrics import MIN_SHARE, audit_attribute

FORMATS = {".md": "markdown", ".html": "html", ".htm": "html", ".json": "json"}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fairaudit",
        description="Audit automated decisions for adverse impact across demographic groups.")
    p.add_argument("csv", help="CSV with one row per person")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--outcome", metavar="COL", help="yes/no decision column (e.g. hired)")
    target.add_argument("--score", metavar="COL", help="numeric score column; split at the median")
    p.add_argument("--by", nargs="+", required=True, metavar="COL",
                   help="protected attribute column(s) to audit")
    p.add_argument("--no-intersections", action="store_true",
                   help="skip the combined (intersectional) audit when several --by are given")
    p.add_argument("--min-share", type=float, default=MIN_SHARE, metavar="F",
                   help=f"exclude groups below this share of records (default {MIN_SHARE})")
    p.add_argument("-o", "--out", action="append", default=[], metavar="FILE",
                   help="write report(s); format from extension: .md .html .json (repeatable)")
    p.add_argument("--fail", action="store_true",
                   help="exit with code 2 if any group shows adverse impact (for CI)")
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        ds = load(args.csv, args.outcome, args.score)
        missing = [c for c in args.by if c not in ds.rows[0]]
        if missing:
            raise ValueError(f"Column(s) not found: {', '.join(missing)}")
        plan = [[c] for c in args.by]
        if len(args.by) > 1 and not args.no_intersections:
            plan.append(args.by)
        audits = [audit_attribute(" × ".join(cols), ds.labels(cols), ds.outcomes, args.min_share)
                  for cols in plan]
    except (OSError, ValueError) as e:
        print(f"fairaudit: error: {e}", file=sys.stderr)
        return 1

    source = Path(args.csv).name
    print(report.to_text(audits, color=sys.stdout.isatty()))
    for out in args.out:
        path = Path(out)
        fmt = FORMATS.get(path.suffix.lower())
        if not fmt:
            print(f"fairaudit: skipping {out}: use .md, .html or .json", file=sys.stderr)
            continue
        render = {"markdown": report.to_markdown, "html": report.to_html, "json": report.to_json}[fmt]
        path.write_text(render(audits, source, ds.mode), encoding="utf-8")
        print(f"→ wrote {path}")

    adverse, _ = report.summary(audits)
    return 2 if args.fail and adverse else 0
