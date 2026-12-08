"""Command-line interface: `python -m parity data.csv --group sex --outcome hired`."""

import argparse
import sys
from pathlib import Path

from .data import load_csv
from .metrics import audit
from .report import to_html, to_json, to_markdown, to_text


def build_parser():
    p = argparse.ArgumentParser(
        prog="parity",
        description="Audit automated decisions for adverse impact across demographic groups.",
        epilog="Example: parity applicants.csv -g sex -g race -o advanced --label qualified --html report.html",
    )
    p.add_argument("csv", help="CSV file with one row per decision")
    p.add_argument("-g", "--group", action="append", required=True, metavar="COL",
                   help="demographic column to audit (repeat for several; pairs are audited intersectionally)")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("-o", "--outcome", metavar="COL", help="column with the yes/no decision")
    src.add_argument("-s", "--score", metavar="COL", help="numeric score column; audits rate of scoring above median")
    p.add_argument("-l", "--label", metavar="COL", help="optional ground-truth column (enables TPR/FPR)")
    p.add_argument("--positive", action="append", metavar="VALUE",
                   help="value meaning a positive outcome (repeatable; default: 1, yes, true, hired, ...)")
    p.add_argument("--threshold", type=float, default=0.8, help="impact-ratio threshold (default 0.8)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-share", type=float, default=0.02,
                   help="groups below this share of records are not flagged (default 0.02)")
    p.add_argument("--depth", type=int, default=2,
                   help="intersection depth: 1 = attributes alone, 2 = also pairs like sex × race (default 2)")
    p.add_argument("--html", metavar="PATH", help="write a self-contained HTML report")
    p.add_argument("--md", metavar="PATH", help="write a Markdown report")
    p.add_argument("--json", metavar="PATH", help="write machine-readable JSON ('-' for stdout)")
    p.add_argument("--strict", action="store_true", help="exit with status 1 if any group is flagged (for CI)")
    p.add_argument("-q", "--quiet", action="store_true", help="don't print the terminal summary")
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        records, mode = load_csv(args.csv, args.group, outcome=args.outcome, score=args.score,
                                 label=args.label, positive=args.positive)
    except (OSError, ValueError) as err:
        print(f"parity: error: {err}", file=sys.stderr)
        return 2

    report = audit(records, args.group, mode=mode, threshold=args.threshold, alpha=args.alpha,
                   min_share=args.min_share, depth=args.depth)

    if args.json == "-":
        print(to_json(report))
    elif not args.quiet:
        print(to_text(report, color=sys.stdout.isatty()))

    outputs = {args.html: lambda: to_html(report), args.md: lambda: to_markdown(report),
               (args.json if args.json != "-" else None): lambda: to_json(report)}
    for path, render in outputs.items():
        if path:
            Path(path).write_text(render(), encoding="utf-8")
            print(f"wrote {path}", file=sys.stderr)

    return 1 if args.strict and not report.passed else 0
