"""Command line: `takehome analyze`, `takehome pool`, `takehome sample`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, analysis, pool, report, sample, trips


def _analyze(args: argparse.Namespace) -> int:
    st = analysis.Settings(args.min_wage, args.cost_per_mile, args.gap)
    data = trips.load(args.csv)
    result = analysis.audit(data, trips.sessionize(data, st.max_gap_min), st)
    print(report.text(result))
    if args.html:
        Path(args.html).write_text(report.html(result, args.title), encoding="utf-8")
        print(f"\nReport written to {args.html}")
    if args.json:
        Path(args.json).write_text(report.to_json(result), encoding="utf-8")
        print(f"Shareable summary (no trip details) written to {args.json}")
    return 0


def _pool(args: argparse.Namespace) -> int:
    result = pool.pool(pool.load_summaries(args.summaries))
    print(json.dumps(result, indent=2) if args.as_json else pool.pool_text(result))
    return 0


def _sample(args: argparse.Namespace) -> int:
    n = sample.write(args.out, weeks=args.weeks, seed=args.seed)
    print(f"Wrote {n} synthetic trips to {args.out}")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="takehome", description="See what gig work really pays.")
    p.add_argument("--version", action="version", version=f"takehome {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("analyze", help="audit a CSV of your trips")
    a.add_argument("csv", help="columns: start, end, pay [, tips, miles, fare]")
    a.add_argument("--min-wage", type=float, default=15.00, help="local hourly minimum wage (default 15.00)")
    a.add_argument("--cost-per-mile", type=float, default=0.70, help="vehicle cost per mile (default 0.70)")
    a.add_argument("--gap", type=float, default=45, help="minutes of gap that end a session (default 45)")
    a.add_argument("--html", help="write an HTML report here")
    a.add_argument("--json", help="write a shareable aggregate summary here")
    a.add_argument("--title", default="Takehome pay audit", help="title for the HTML report")
    a.set_defaults(func=_analyze)

    po = sub.add_parser("pool", help="combine several workers' JSON summaries")
    po.add_argument("summaries", nargs="+")
    po.add_argument("--json", dest="as_json", action="store_true", help="print JSON instead of text")
    po.set_defaults(func=_pool)

    s = sub.add_parser("sample", help="write a synthetic trip log to try things out")
    s.add_argument("out")
    s.add_argument("--weeks", type=int, default=12)
    s.add_argument("--seed", type=int, default=7)
    s.set_defaults(func=_sample)

    args = p.parse_args(argv)
    try:
        return args.func(args)
    except (trips.TripError, ValueError, OSError) as exc:
        print(f"takehome: {exc}", file=sys.stderr)
        return 2
