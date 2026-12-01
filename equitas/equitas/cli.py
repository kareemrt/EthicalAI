"""Command-line interface: `equitas data.csv --outcome hired --attrs gender,race`."""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

from . import __version__
from .audit import Settings, run_audit
from .charts import impact_chart
from .report import to_html, to_json, to_markdown, to_text


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="equitas",
        description="Audit automated decisions (hiring, lending, housing...) for adverse impact.",
    )
    p.add_argument("csv", type=Path, help="CSV file with one row per decision")
    p.add_argument("-o", "--outcome", required=True, help="column with the decision (0/1, yes/no) or a score")
    p.add_argument("-a", "--attrs", required=True, help="comma-separated protected-attribute columns")
    p.add_argument("-l", "--label", help="optional ground-truth column (e.g. 'qualified') for TPR/FPR gaps")
    p.add_argument("-t", "--threshold", type=float, help="treat outcome as a score; selected if >= threshold")
    p.add_argument("--impact", type=float, default=0.80, help="impact-ratio threshold (default 0.80)")
    p.add_argument("--alpha", type=float, default=0.05, help="significance level (default 0.05)")
    p.add_argument("--min-n", type=int, default=30, help="groups smaller than this are 'small sample'")
    p.add_argument("--no-intersections", action="store_true", help="skip combined groups (e.g. gender × race)")
    p.add_argument("--html", type=Path, help="write a standalone HTML report")
    p.add_argument("--md", type=Path, help="write a Markdown report")
    p.add_argument("--json", type=Path, help="write machine-readable JSON")
    p.add_argument("--svg-dir", type=Path, help="write one SVG chart per dimension into this folder")
    p.add_argument("--strict", action="store_true", help="exit 1 on 'warn' as well as 'fail' (for CI)")
    p.add_argument("-q", "--quiet", action="store_true", help="no terminal summary")
    p.add_argument("--version", action="version", version=f"equitas {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        with args.csv.open(newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        settings = Settings(args.impact, args.alpha, min_n=args.min_n, intersectional=not args.no_intersections)
        audit = run_audit(
            rows,
            outcome=args.outcome,
            attributes=[a.strip() for a in args.attrs.split(",") if a.strip()],
            label=args.label,
            threshold=args.threshold,
            settings=settings,
            source=args.csv.name,
        )
    except (OSError, ValueError) as e:
        print(f"equitas: error: {e}", file=sys.stderr)
        return 2

    charts: dict[str, str] = {}
    if args.svg_dir:
        args.svg_dir.mkdir(parents=True, exist_ok=True)
        for d in audit.dimensions:
            path = args.svg_dir / f"impact-{_slug(d.name)}.svg"
            path.write_text(impact_chart(d, settings.impact_threshold), encoding="utf-8")
            charts[d.name] = path.as_posix()
    if args.md:
        base = args.md.parent.resolve()
        rel = {k: Path(v).resolve().relative_to(base).as_posix() if Path(v).resolve().is_relative_to(base) else v
               for k, v in charts.items()}
        args.md.write_text(to_markdown(audit, rel), encoding="utf-8")
    if args.html:
        args.html.write_text(to_html(audit), encoding="utf-8")
    if args.json:
        args.json.write_text(to_json(audit), encoding="utf-8")
    if not args.quiet:
        print(to_text(audit, color=sys.stdout.isatty()))

    failing = {"fail", "warn"} if args.strict else {"fail"}
    return 1 if audit.status in failing else 0


if __name__ == "__main__":
    raise SystemExit(main())
