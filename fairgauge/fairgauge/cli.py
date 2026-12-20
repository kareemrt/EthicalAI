"""Command-line entry point:  python -m fairgauge decisions.csv --by sex race --outcome hired"""

from __future__ import annotations

import argparse
import sys

from . import __version__, metrics, report
from .data import DataError, load

FORMATS = {"text": report.text, "md": report.markdown, "json": report.to_json}
SEVERITY = {"never": 99, "adverse": 2, "watch": 1}
RANK = {metrics.OK: 0, metrics.WATCH: 1, metrics.ADVERSE: 2}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="fairgauge",
        description="Audit automated decisions for adverse impact (four-fifths rule, NYC LL144 style).")
    p.add_argument("csv", help="decisions file, one row per person")
    p.add_argument("--by", nargs="+", required=True, metavar="COL",
                   help="demographic column(s) to audit, e.g. --by sex race")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("--outcome", metavar="COL", help="yes/no column: was the person selected?")
    src.add_argument("--score", metavar="COL", help="numeric column: selected = score above median")
    p.add_argument("--cutoff", type=float, metavar="X", help="score cutoff instead of the median")
    p.add_argument("--label", metavar="COL", help="optional yes/no ground truth, adds TPR/FPR")
    p.add_argument("--threshold", type=float, default=0.8, help="impact-ratio threshold (default 0.8)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-share", type=float, default=0.02,
                   help="skip groups below this share of data (default 0.02)")
    p.add_argument("--no-intersections", action="store_true", help="don't audit combined groups")
    p.add_argument("--format", choices=FORMATS, default="text", help="stdout format (default text)")
    p.add_argument("--html", metavar="FILE", help="also write a standalone HTML report")
    p.add_argument("--svg", metavar="FILE", help="also write the impact-ratio chart as SVG")
    p.add_argument("--fail-on", choices=SEVERITY, default="never",
                   help="exit 1 if the verdict is at least this bad (for CI)")
    p.add_argument("--version", action="version", version=f"fairgauge {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        data = load(args.csv, args.by, outcome=args.outcome, score=args.score,
                    label=args.label, threshold=args.cutoff)
    except (OSError, DataError) as exc:
        print(f"fairgauge: {exc}", file=sys.stderr)
        return 2

    audit = metrics.run(data, args.threshold, args.alpha, args.min_share,
                        intersections=not args.no_intersections)
    print(FORMATS[args.format](audit))

    if args.html:
        with open(args.html, "w", encoding="utf-8") as fh:
            fh.write(report.html(audit, source=args.csv))
    if args.svg:
        with open(args.svg, "w", encoding="utf-8") as fh:
            fh.write(report.chart(audit))

    return 1 if RANK[audit.verdict] >= SEVERITY[args.fail_on] else 0
