"""Command-line entry point: `fairgauge data.csv --attrs gender race --pred score`."""
from __future__ import annotations

import argparse
import sys

from . import __version__
from .audit import Config, audit
from .data import load_csv
from .report import to_html, to_json, to_markdown, to_text

EXIT = {"PASS": 0, "WARN": 0, "FAIL": 1}


def parse(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="fairgauge", description="Audit automated decisions for disparate impact.")
    p.add_argument("csv", help="CSV with one row per person")
    p.add_argument("--attrs", nargs="+", required=True, help="protected-attribute columns (e.g. gender race)")
    p.add_argument("--pred", required=True, help="model decision (yes/no) or score column")
    p.add_argument("--label", help="optional ground-truth outcome column (enables TPR/FPR checks)")
    p.add_argument("--threshold", type=float, help="score cut-off; default: sample median")
    p.add_argument("--intersections", action="store_true", help="also audit pairwise groups (gender × race, ...)")
    p.add_argument("--ratio", type=float, default=0.8, help="impact-ratio threshold (default 0.8)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-share", type=float, default=0.02, help="judge only groups above this share")
    p.add_argument("--tpr-gap", type=float, default=0.10, help="max equal-opportunity gap (default 0.10)")
    p.add_argument("--html", metavar="FILE", help="write an HTML report")
    p.add_argument("--md", metavar="FILE", help="write a Markdown report")
    p.add_argument("--json", metavar="FILE", help="write a JSON report ('-' for stdout)")
    p.add_argument("--strict", action="store_true", help="exit non-zero on warnings too")
    p.add_argument("--quiet", action="store_true", help="no terminal summary")
    p.add_argument("--version", action="version", version=f"fairgauge {__version__}")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    cfg = Config(attrs=args.attrs, pred=args.pred, label=args.label, threshold=args.threshold,
                 intersections=args.intersections, ratio=args.ratio, alpha=args.alpha,
                 min_share=args.min_share, tpr_gap=args.tpr_gap)
    try:
        result = audit(load_csv(args.csv), cfg)
    except (OSError, ValueError) as exc:
        print(f"fairgauge: error: {exc}", file=sys.stderr)
        return 2

    for path, render in ((args.html, to_html), (args.md, to_markdown), (args.json, to_json)):
        if path == "-":
            print(render(result))
        elif path:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(render(result))
    if not args.quiet and args.json != "-":
        print(to_text(result))
    code = EXIT[result.verdict]
    return 1 if args.strict and result.verdict == "WARN" else code
