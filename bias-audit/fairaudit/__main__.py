"""Command-line entry point: `python -m fairaudit decisions.csv --outcome hired --groups sex,race`."""
from __future__ import annotations

import argparse
import sys

from . import __version__, run
from .report import RENDERERS


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="fairaudit",
        description="Audit automated decisions (hiring, lending, admissions) for disparate impact.",
    )
    p.add_argument("csv", help="CSV file with one row per decision")
    p.add_argument("-g", "--groups", required=True, help="comma-separated protected attributes, e.g. sex,race")
    src = p.add_mutually_exclusive_group(required=True)
    src.add_argument("-o", "--outcome", help="yes/no column: was the person selected?")
    src.add_argument("-s", "--score", help="numeric score column; 'selected' = above the median")
    p.add_argument("-l", "--label", help="optional ground-truth column (qualified yes/no) for TPR/FPR gaps")
    p.add_argument("-f", "--format", choices=RENDERERS, default="md", help="output format (default: md)")
    p.add_argument("--out", help="write report to this file instead of stdout")
    p.add_argument("--no-intersect", action="store_true", help="skip intersectional groups (e.g. sex × race)")
    p.add_argument("--strict", action="store_true", help="exit with code 1 if adverse impact is found (CI gate)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)

    try:
        audits = run(a.csv, [g.strip() for g in a.groups.split(",") if g.strip()],
                     outcome=a.outcome, score=a.score, label=a.label, intersect=not a.no_intersect)
    except (OSError, ValueError) as e:
        print(f"fairaudit: error: {e}", file=sys.stderr)
        return 2

    text = RENDERERS[a.format](audits, a.csv)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text + "\n")
    else:
        sys.stdout.write(text + "\n")
    return 1 if a.strict and any(x.has_adverse for x in audits) else 0


if __name__ == "__main__":
    sys.exit(main())
