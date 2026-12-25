"""Command line: read two spreadsheets, print a plan."""

import argparse
import sys
from pathlib import Path

from . import model, report, solve


def _positive(kind):
    def parse(value):
        number = kind(value)
        if not 0 < number < float("inf"):
            raise ValueError
        return number
    parse.__name__ = "positive number"
    return parse


def parser():
    p = argparse.ArgumentParser(
        prog="breathable",
        description="Decide which rooms get the air cleaners when smoke arrives.")
    p.add_argument("rooms", help="CSV of rooms: room, people, hours, area_m2, ...")
    p.add_argument("kits", help="CSV of air cleaners: kit, cadr_m3h, cost")
    p.add_argument("-b", "--budget", type=_positive(int), required=True,
                   help="what you can spend, in the currency of the kits file")
    p.add_argument("-g", "--goal", choices=solve.GOALS, default="total",
                   help="total: least smoke breathed overall (default). "
                        "worst: help the smokiest room first")
    p.add_argument("--max-per-room", type=_positive(int), default=2, metavar="N",
                   help="most cleaners in one room, for noise and space (default 2)")
    p.add_argument("--real-world", type=_positive(float), default=0.6, metavar="X",
                   help="share of the rated CADR you expect in use (default 0.6)")
    p.add_argument("--outdoor", type=_positive(float), default=150, metavar="UG",
                   help="outdoor PM2.5 to show results for, in ug/m3 (default 150)")
    p.add_argument("--html", metavar="FILE", help="also write a printable report")
    p.add_argument("--svg", metavar="DIR", help="also write the two charts")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        rooms = model.load_rooms(args.rooms)
        kits = model.load_kits(args.kits, args.real_world)
    except (OSError, ValueError) as e:
        print(f"breathable: {e}", file=sys.stderr)
        return 2

    choices = solve.options(kits, args.max_per_room)
    plan = solve.GOALS[args.goal](rooms, choices, args.budget)
    simple = solve.busiest_first(rooms, kits, args.budget, args.max_per_room)

    nothing = [solve.NOTHING] * len(rooms)
    today = solve.total_dose(rooms, nothing)
    avoided = lambda picks: 1 - solve.total_dose(rooms, picks) / today
    worst = lambda picks: max(r.ratio(o.cadr) for r, o in zip(rooms, picks) if r.dose())
    facts = {
        "headline": f"This plan avoids {avoided(plan.picks):.0%} of the smoke "
                    f"people would breathe indoors, for {plan.cost:,}.",
        "compare": f"Giving cleaners to the busiest rooms first would avoid "
                   f"{avoided(simple):.0%} on the same budget.",
        "worst": f"Smokiest room in use: {worst(nothing):.0%} of outdoor levels today, "
                 f"{worst(plan.picks):.0%} with the plan.",
        "assume": f"Assumes cleaners deliver {args.real_world:.0%} of their rated CADR, "
                  "and that air mixes evenly within each room."
                  + (" Percentages count some rooms extra, using your weights."
                     if any(r.weight != 1 for r in rooms) else ""),
        "outdoor": args.outdoor,
        "cost": plan.cost,
    }
    print(report.text(rooms, plan.picks, facts))

    if args.html or args.svg:
        ours = solve.least_total(rooms, choices, 2 * args.budget).curve
        common = [(b, solve.total_dose(rooms, solve.busiest_first(
            rooms, kits, b, args.max_per_room))) for b, _ in ours]
        charts = (report.rooms_chart(rooms, plan.picks),
                  report.curve_chart(ours, common, args.budget, today))
        try:
            if args.svg:
                folder = Path(args.svg)
                folder.mkdir(parents=True, exist_ok=True)
                for name, chart in zip(("rooms.svg", "curve.svg"), charts):
                    (folder / name).write_text(chart, encoding="utf-8")
            if args.html:
                Path(args.html).write_text(
                    report.html(rooms, plan.picks, facts, charts), encoding="utf-8")
        except OSError as e:
            print(f"breathable: {e}", file=sys.stderr)
            return 2
    return 0
