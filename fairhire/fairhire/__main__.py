"""Command line: python -m fairhire applicants.csv --outcome selected --groups sex race"""

import argparse
import sys

from . import report
from .audit import Settings, run
from .data import InputError, load

FORMATS = {"text": report.to_text, "md": report.to_markdown, "html": report.to_html, "json": report.to_json}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        prog="fairhire",
        description="Audit hiring outcomes for adverse impact (NYC LL144 / EEOC four-fifths rule).",
    )
    p.add_argument("csv", help="applicant-level CSV file")
    target = p.add_mutually_exclusive_group(required=True)
    target.add_argument("--outcome", metavar="COL", help="binary column: selected / advanced (1/0, yes/no …)")
    target.add_argument("--score", metavar="COL", help="numeric score column (scoring-rate mode)")
    p.add_argument("--groups", nargs="+", default=["sex", "race"], metavar="COL",
                   help="demographic columns (default: sex race)")
    p.add_argument("--no-intersectional", action="store_true", help="skip the combined category")
    p.add_argument("-f", "--format", choices=FORMATS, default="text")
    p.add_argument("-o", "--output", metavar="FILE", help="write report here (default: stdout)")
    p.add_argument("--threshold", type=float, default=0.8, help="impact-ratio threshold (default 0.8)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-share", type=float, default=0.02,
                   help="exclude categories below this share of applicants (default 0.02)")
    p.add_argument("--svg-dir", metavar="DIR", help="also save one SVG chart per dimension")
    args = p.parse_args(argv)

    try:
        ds = load(args.csv, args.groups, args.outcome, args.score, not args.no_intersectional)
    except (InputError, OSError) as e:
        print(f"fairhire: {e}", file=sys.stderr)
        return 2

    audit = run(ds, Settings(args.threshold, args.alpha, args.min_share))
    rendered = FORMATS[args.format](audit)

    if args.output:
        with open(args.output, "w", encoding="utf-8") as fh:
            fh.write(rendered)
        print(report.to_text(audit), f"\nreport written to {args.output}", sep="\n", file=sys.stderr)
    else:
        print(rendered)

    if args.svg_dir:
        import pathlib
        out = pathlib.Path(args.svg_dir)
        out.mkdir(parents=True, exist_ok=True)
        for d in audit.dimensions:
            slug = "-".join(w for w in "".join(c if c.isalnum() else " " for c in d.name).split())
            (out / f"{slug}.svg").write_text(report.to_svg(d, args.threshold, standalone=True), encoding="utf-8")

    return 1 if audit.flags else 0  # non-zero lets CI pipelines block a biased model


if __name__ == "__main__":
    sys.exit(main())
