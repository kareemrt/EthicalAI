"""Command-line entry point:  python -m fairlens data.csv --attr gender --outcome hired"""

from __future__ import annotations

import argparse
import csv
import sys
from itertools import combinations
from pathlib import Path

from . import __version__
from .metrics import FAIL, WARN, audit
from .report import RENDERERS, to_svg


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="fairlens", description="Audit automated decisions for adverse impact.")
    p.add_argument("csv", type=Path, help="CSV with one row per decision")
    p.add_argument("-a", "--attr", action="append", required=True, help="protected attribute column (repeatable; join with + for intersections)")
    p.add_argument("-y", "--outcome", required=True, help="decision column (1/yes/hired/approved = selected)")
    p.add_argument("-l", "--label", help="optional ground-truth column (1 = actually qualified) for equal-opportunity checks")
    p.add_argument("--intersect", action="store_true", help="also audit every pair of attributes combined")
    p.add_argument("-t", "--threshold", type=float, default=0.8, help="impact-ratio threshold (default 0.8, the four-fifths rule)")
    p.add_argument("--min-n", type=int, default=30, help="groups smaller than this are flagged small-sample (default 30)")
    p.add_argument("-f", "--format", choices=RENDERERS, default="md", help="report format (default md)")
    p.add_argument("-o", "--out", type=Path, help="write report here instead of stdout")
    p.add_argument("--svg-dir", type=Path, help="also write one impact-ratio chart per attribute")
    p.add_argument("--strict", action="store_true", help="exit non-zero on WARN as well as FAIL")
    p.add_argument("--version", action="version", version=f"fairlens {__version__}")
    args = p.parse_args(argv)

    with args.csv.open(newline="", encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(fh))

    attrs = list(args.attr)
    if args.intersect:
        attrs += ["+".join(pair) for pair in combinations(args.attr, 2)]

    try:
        result = audit(rows, attrs, args.outcome, label=args.label, threshold=args.threshold, min_n=args.min_n)
    except (KeyError, ValueError) as e:
        p.error(str(e).strip("'\""))

    report = RENDERERS[args.format](result)
    if args.out:
        args.out.write_text(report + "\n", encoding="utf-8")
        print(f"{result.status}: report written to {args.out}", file=sys.stderr)
    else:
        print(report)

    if args.svg_dir:
        args.svg_dir.mkdir(parents=True, exist_ok=True)
        for at in result.attributes:
            (args.svg_dir / f"{at.attribute.replace('+', '_x_')}.svg").write_text(to_svg(at, args.threshold), encoding="utf-8")

    bad = {FAIL, WARN} if args.strict else {FAIL}
    return 1 if result.status in bad else 0


if __name__ == "__main__":
    sys.exit(main())
