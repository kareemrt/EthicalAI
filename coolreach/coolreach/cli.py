"""Command line: python -m coolreach areas.csv sites.csv -k 10"""

import argparse
import json
import math
import sys
from pathlib import Path

from . import report
from .model import InputError, load_areas, load_sites, reach_table
from .solve import GOALS, solve


def main(argv=None):
    args = _parser().parse_args(argv)
    try:
        areas, sites = load_areas(args.areas), load_sites(args.sites)
        if not sum(a.people for a in areas):
            raise InputError(f"{args.areas}: nobody lives in these areas")
        plan = solve(areas, sites, reach_table(areas, sites, args.walk, args.detour), args.k, args.goal)
        summary = report.summarise(areas, sites, plan, args.goal, args.walk, args.detour)
        if args.html:
            Path(args.html).write_text(report.html_page(areas, sites, plan, summary), encoding="utf-8")
        if args.svg:
            folder = Path(args.svg)
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "map.svg").write_text(report.map_svg(areas, sites, plan), encoding="utf-8")
            (folder / "groups.svg").write_text(report.groups_svg(summary), encoding="utf-8")
    except (InputError, OSError, UnicodeDecodeError) as err:
        print(f"coolreach: {err}", file=sys.stderr)
        return 2
    print(json.dumps(summary, indent=2, ensure_ascii=False) if args.json else report.text(summary))
    return 0


def _parser():
    p = argparse.ArgumentParser(
        prog="coolreach", description="Place cooling centres where the people most at risk can walk to them.")
    p.add_argument("areas", help="CSV: id, group, lat, lon, people")
    p.add_argument("sites", help="CSV: id, name, lat, lon, open (yes/no)")
    p.add_argument("-k", type=_at_least(int, 0), default=5, help="how many new sites to open; 0 checks what exists (default 5)")
    p.add_argument("--goal", choices=GOALS, default="most", help="reach the most people, or favour poorly served groups")
    p.add_argument("--walk", type=_at_least(float, 1), default=800, help="longest walk, in metres (default 800, about 10 minutes)")
    p.add_argument("--detour", type=_at_least(float, 1), default=1.3, help="street distance / straight-line distance (default 1.3)")
    p.add_argument("--html", metavar="FILE", help="write a one-file report with a map")
    p.add_argument("--svg", metavar="FOLDER", help="write map.svg and groups.svg")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    return p


def _at_least(kind, low):
    def parse(text):
        value = kind(text)
        if not low <= value < math.inf:
            raise argparse.ArgumentTypeError(f"must be {low} or more")
        return value
    parse.__name__ = kind.__name__  # argparse shows this in "invalid int value"
    return parse
