"""Command line: `firstdig replay` tests the idea on past digs, `firstdig plan` picks new ones."""

import argparse
import csv
import sys
from pathlib import Path

from . import charts
from .lines import load
from .plan import by_group, plan
from .replay import calibration, gains, hit_rates, lift_range, missed_below, replay


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        lines = load(args.csv, args.years, args.kinds)
        args.run(lines, args)
    except (ValueError, OSError) as problem:
        sys.exit(f"firstdig: {problem}")


def run_replay(lines, args):
    if not 0 < args.share <= 1:
        raise ValueError("--share must be above 0 and at most 1")
    months = replay(lines, args.since)
    rates, (low, high) = hit_rates(months, args.share), lift_range(months, args.share)
    digs, bad = sum(len(m.model) for m in months), sum(sum(m.model) for m in months)
    print(f"Replayed {digs:,} past digs, {months[0].name} to {months[-1].name}; "
          f"{bad:,} found lead or galvanized pipe.\n")
    print(f"If only the top {args.share:.0%} of each month's list had been dug, hit rate would be:")
    for name, key in (("firstdig", "model"), ("oldest first", "oldest"), ("average dig", "average")):
        print(f"  {name:<13}{rates[key]:>6.1%}  {'█' * round(rates[key] * 60)}")
    if rates["average"]:
        print(f"\nLift over the average dig: {rates['model'] / rates['average']:.2f}x "
              f"(95% range {low:.2f} to {high:.2f}, resampling months)")
    print("\nCan the percentages be trusted?\n  model said     digs   average said   actually bad")
    for lo, hi, n, said, was in calibration(months):
        print(f"  {lo:>4.0%} to {hi:<5.0%}{n:>6,}{said:>14.1%}{was:>15.1%}")
    missed, total = missed_below(months)
    if missed:
        print(f"\nA low score is not an all-clear: {missed:,} of {total:,} bad pipes were scored under 10%.")
    if args.chart:
        Path(args.chart).write_text(charts.gains_chart(gains(months), "Bad pipes found sooner"), encoding="utf-8")
        print(f"\nChart: {args.chart}")


def run_plan(lines, args):
    chosen, scored = plan(lines, args.digs, args.check, args.seed)
    if not scored:
        raise ValueError("no lines with status 'unknown': nothing to plan")
    blind = sum(d.nearby == 0 for d in scored)
    checks = sum(d.why == "random check" for d in chosen)
    print(f"{len(scored):,} unknown lines. {len(chosen):,} digs planned, {checks:,} of them random checks.")
    print(f"Expected finds: about {sum(d.chance for d in chosen):.0f}, against "
          f"{len(chosen) * sum(d.chance for d in scored) / len(scored):.0f} for the same digs at random.")
    print(f"{blind:,} unknown lines have no verified dig in their 500 m square: treat those estimates as guesses.")

    if args.group:
        print(f"\n  {args.group:<14}unknown   share of expected bad   share of digs   no nearby evidence")
        for name, n, expected, share, unseen in by_group(chosen, scored, args.group):
            print(f"  {name[:13]:<14}{n:>7,}{expected:>24.0%}{share:>16.0%}{unseen:>21,}")

    with open(args.out, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["order", "id", "chance", "why", "digs_nearby"])
        for order, d in enumerate(chosen, 1):
            writer.writerow([order, d.line.id, f"{d.chance:.3f}", d.why, d.nearby])
    print(f"\nDig list: {args.out}")
    if args.map:
        Path(args.map).write_text(charts.city_map(scored, "Where bad pipes are likeliest"), encoding="utf-8")
        print(f"Map: {args.map}")


def _parser():
    shared = argparse.ArgumentParser(add_help=False)
    shared.add_argument("csv", help="inventory with id and status columns (see README)")
    names = lambda text: [n.strip() for n in text.split(",") if n.strip()]
    shared.add_argument("--years", type=names, default=[], help="year columns to learn from, best first")
    shared.add_argument("--kinds", type=names, default=[], help="category columns to learn from")

    parser = argparse.ArgumentParser(prog="firstdig", description="Find buried lead water pipes in fewer digs.")
    commands = parser.add_subparsers(required=True)

    p = commands.add_parser("replay", parents=[shared], help="test the model on your past digs")
    p.add_argument("--since", default="", help="first month to test, e.g. 2026-01")
    p.add_argument("--share", type=float, default=0.25, help="share of each month's list to dig (default 0.25)")
    p.add_argument("--chart", help="write the gains curve to this SVG")
    p.set_defaults(run=run_replay)

    p = commands.add_parser("plan", parents=[shared], help="choose the next digs")
    p.add_argument("--digs", type=int, required=True, help="how many digs you can afford")
    p.add_argument("--check", type=float, default=0.1, help="share of digs chosen at random (default 0.1)")
    p.add_argument("--group", help="column to report shares by, e.g. ward")
    p.add_argument("--seed", type=int, default=0, help="seed for the random checks")
    p.add_argument("--out", default="digs.csv", help="dig list to write (default digs.csv)")
    p.add_argument("--map", help="write the city map to this SVG")
    p.set_defaults(run=run_plan)
    return parser


if __name__ == "__main__":
    main()
