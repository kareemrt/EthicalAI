"""Command-line interface: `python -m parity data.csv --outcome hired --by sex race`."""

import argparse
import os
import re
import sys

from . import __version__
from .audit import load_csv, run
from .report import to_html, to_json, to_markdown, to_svg, to_text


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="parity",
        description="Audit automated decisions (hiring, lending, admissions...) for adverse impact.",
        epilog="Exit codes: 0 = no adverse impact (or --strict not set), 1 = adverse impact "
               "found with --strict, 2 = bad input.")
    p.add_argument("csv", help="CSV file, one row per person")
    p.add_argument("-o", "--outcome", required=True,
                   help="column with the decision (yes/no, 1/0, hired...) or a score with --score")
    p.add_argument("-b", "--by", nargs="+", required=True, metavar="COLUMN",
                   help="demographic column(s) to audit, e.g. sex race age_band")
    p.add_argument("-s", "--score", action="store_true",
                   help="outcome is numeric; audit the rate of scoring above the median (NYC LL144)")
    p.add_argument("-x", "--intersect", action="store_true",
                   help="also audit every combination of the --by columns (e.g. sex × race)")
    p.add_argument("--threshold", type=float, default=0.8, help="impact-ratio threshold (default 0.8)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-share", type=float, default=0.02,
                   help="exclude groups smaller than this share of the sample (default 0.02)")
    p.add_argument("--html", metavar="PATH", help="write a standalone HTML report")
    p.add_argument("--md", metavar="PATH", help="write a Markdown report")
    p.add_argument("--json", metavar="PATH", help="write machine-readable JSON")
    p.add_argument("--svg", metavar="DIR", help="write one SVG chart per attribute into DIR")
    p.add_argument("--strict", action="store_true",
                   help="exit with code 1 if any group shows adverse impact (for CI gates)")
    p.add_argument("-q", "--quiet", action="store_true", help="don't print the terminal report")
    p.add_argument("-V", "--version", action="version", version=f"parity {__version__}")
    return p.parse_args(argv)


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"wrote {path}", file=sys.stderr)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        report = run(load_csv(args.csv), args.outcome, args.by, score=args.score,
                     intersect=args.intersect, threshold=args.threshold, alpha=args.alpha,
                     min_share=args.min_share, source=os.path.basename(args.csv))
    except (OSError, ValueError) as e:
        print(f"parity: error: {e}", file=sys.stderr)
        return 2

    if not args.quiet:
        print(to_text(report))
    for path, render in [(args.html, to_html), (args.md, to_markdown), (args.json, to_json)]:
        if path:
            _write(path, render(report))
    if args.svg:
        for a in report.audits:
            slug = re.sub(r"[^a-z0-9]+", "-", a.attribute.lower()).strip("-")
            _write(os.path.join(args.svg, f"{slug}.svg"), to_svg(a, report.threshold))
    return 1 if args.strict and report.adverse else 0


if __name__ == "__main__":
    sys.exit(main())
