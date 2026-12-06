"""Command-line entry point: `python -m fairaudit decisions.csv --groups sex race --outcome hired`."""

import argparse
import sys
from pathlib import Path

from .data import load_csv
from .metrics import FAIL, WARN, audit
from .report import RENDERERS, to_text


def parse_args(argv=None):
    p = argparse.ArgumentParser(
        prog="fairaudit",
        description="Audit an automated decision tool for adverse impact across demographic groups.")
    p.add_argument("csv", help="decision log, one row per person")
    p.add_argument("-g", "--groups", nargs="+", required=True, metavar="COL",
                   help="demographic columns to audit, e.g. sex race")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("-o", "--outcome", metavar="COL", help="yes/no decision column")
    src.add_argument("-s", "--score", metavar="COL",
                     help="numeric score column; 'selected' = above the median")
    p.add_argument("-l", "--label", metavar="COL",
                   help="optional ground-truth column (e.g. qualified) for error-rate gaps")
    p.add_argument("-t", "--threshold", type=float, default=0.8,
                   help="minimum acceptable impact ratio (default 0.8)")
    p.add_argument("--min-share", type=float, default=0.02,
                   help="exclude categories smaller than this share of records (default 0.02)")
    p.add_argument("--no-intersections", action="store_true",
                   help="skip the combined (e.g. sex × race) audit")
    p.add_argument("--out", nargs="+", default=[], metavar="FILE",
                   help="write reports; format from extension: .html .md .json .txt")
    p.add_argument("--strict", action="store_true",
                   help="exit 1 on REVIEW as well as FAIL (useful in CI)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        records = load_csv(args.csv, args.groups, args.outcome, args.score, args.label)
    except (OSError, ValueError) as e:
        sys.exit(f"fairaudit: {e}")

    audits = audit(records, args.groups, intersectional=not args.no_intersections,
                   threshold=args.threshold, min_share=args.min_share)

    print(to_text(audits, args.threshold))

    ext = {".html": "html", ".htm": "html", ".md": "md", ".json": "json", ".txt": "text"}
    for out in args.out:
        fmt = ext.get(Path(out).suffix.lower())
        if not fmt:
            sys.exit(f"fairaudit: unknown report format for {out}")
        Path(out).write_text(RENDERERS[fmt](audits, args.threshold), encoding="utf-8")
        print(f"→ wrote {out}")

    worst = {a.status for a in audits}
    return 1 if FAIL in worst or (args.strict and WARN in worst) else 0
