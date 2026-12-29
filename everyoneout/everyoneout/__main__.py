"""Command line: python -m everyoneout FOLDER --deadline HH:MM"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

from . import advice, report
from .planner import make_plan
from .town import InputError, load_town, parse_clock


def positive(text):
    value = float(text)
    if not 0 < value < 1000:
        raise argparse.ArgumentTypeError("must be more than 0 and less than 1000")
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="everyoneout",
        description="Plan rides out for people who cannot leave on their own.",
        epilog="Exit code: 0 everyone has a ride, 1 someone does not, 2 the input needs fixing.")
    parser.add_argument("folder", type=Path,
                        help="folder with homes.csv, vehicles.csv, shelters.csv (travel.csv optional)")
    parser.add_argument("--deadline", required=True, metavar="HH:MM",
                        help="everyone must be inside a shelter by then")
    parser.add_argument("--now", metavar="HH:MM", help="start time (default: the clock)")
    parser.add_argument("--speed", type=positive, default=25, metavar="KMH",
                        help="average driving speed, traffic included (default 25)")
    parser.add_argument("--detour", type=positive, default=1.4, metavar="X",
                        help="road distance divided by straight-line distance (default 1.4)")
    parser.add_argument("--html", type=Path, metavar="FILE", help="also write a printable page")
    args = parser.parse_args(argv)

    try:
        now = parse_clock(args.now or datetime.now().strftime("%H:%M"))
        town = load_town(args.folder, now, parse_clock(args.deadline), args.speed, args.detour)
        plan = make_plan(town)
        problems = advice.check(town, plan)
        if problems:  # never hand out a plan that fails its own check
            raise RuntimeError("the plan failed its safety check: " + "; ".join(problems))
        asks = advice.smallest_ask(town) if plan.left else []
        result = report.Result(town, plan, advice.slack(town, plan), asks,
                               args.folder.resolve().name.replace("-", " ").title())
        if args.html:
            args.html.write_text(report.as_html(result), encoding="utf-8")
        print(report.as_text(result), end="")
        if args.html:
            print(f"\nPrintable sheets: {args.html}")
    except (InputError, OSError) as error:
        print(f"everyoneout: {error}", file=sys.stderr)
        return 2
    return 1 if plan.left else 0


if __name__ == "__main__":
    sys.exit(main())
