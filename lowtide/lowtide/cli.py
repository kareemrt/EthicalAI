"""Command-line interface:  lowtide {estimate,schedule,gpus,grids}."""

import argparse
import sys

from . import __version__, render
from .data import DEFAULT_DRAW, DEFAULT_PUE, DEFAULT_WUE, GPUS, GRIDS
from .footprint import Footprint, Workload, fmt
from .schedule import plan
from .sources import fetch_uk, read_csv


def number(text: str) -> float:
    """Accept 7e9, 7B, 70M, 1.5T, 2k."""
    mult = {"k": 1e3, "m": 1e6, "b": 1e9, "g": 1e9, "t": 1e12}
    t = text.strip().lower().replace("_", "").replace(",", "")
    if t and t[-1] in mult:
        return float(t[:-1]) * mult[t[-1]]
    return float(t)


def add_workload(p: argparse.ArgumentParser, required: bool = True) -> None:
    g = p.add_argument_group("workload")
    g.add_argument("--gpu", default="h100", choices=GPUS, metavar="GPU",
                   help="accelerator model (default: h100; see `lowtide gpus`)")
    g.add_argument("-n", "--count", type=int, default=1, help="number of GPUs (default: 1)")
    g.add_argument("--hours", type=float, help="wall-clock hours the job runs")
    g.add_argument("--params", type=number, help="model parameters, e.g. 7B")
    g.add_argument("--tokens", type=number, help="tokens trained on / generated, e.g. 2T")
    g.add_argument("--mode", choices=("train", "infer"), default="train",
                   help="FLOPs = 6·N·D for train, 2·N·D for infer (default: train)")
    g.add_argument("--mfu", type=float, help="model FLOPs utilization (default: 0.40 train, 0.20 infer)")
    g.add_argument("--draw", type=float, default=DEFAULT_DRAW,
                   help=f"average fraction of board power drawn (default: {DEFAULT_DRAW})")
    g.add_argument("--pue", type=float, default=DEFAULT_PUE,
                   help=f"data-center power usage effectiveness (default: {DEFAULT_PUE})")


def workload(a) -> Workload:
    return Workload(gpu=a.gpu, count=a.count, hours=a.hours, params=a.params,
                    tokens=a.tokens, mode=a.mode, mfu=a.mfu, draw=a.draw, pue=a.pue)


def cmd_estimate(a) -> None:
    if a.intensity is not None:
        g, label = a.intensity, "custom"
    else:
        label, g = GRIDS[a.grid]
        label += " avg"
    fp = Footprint(workload(a), g, label, a.wue)
    if a.format == "md":
        print(render.footprint_card(fp))
    elif a.format == "json":
        print(render.footprint_json(fp))
    else:
        others = [fp.at(v, name) for k, (name, v) in GRIDS.items()] if a.compare else []
        print(render.footprint_text(fp, others))


def cmd_schedule(a) -> None:
    if a.csv:
        series, source = read_csv(a.csv), a.csv
    else:
        series = fetch_uk(a.region)
        source = "NESO Carbon Intensity API, GB " + (f"region {a.region}" if a.region else "national")
    kwh = None
    duration = a.duration
    if a.hours or (a.params and a.tokens):
        w = workload(a)
        duration = duration or w.wall_hours
        kwh = Footprint(w, 0, "").kwh
    kwh = a.kwh or kwh
    if not duration:
        sys.exit("lowtide: give --duration (or a workload via --hours / --params --tokens)")
    p = plan(series, duration, a.deadline, a.interruptible)
    print(render.plan_text(p, source, kwh))
    if a.svg:
        with open(a.svg, "w", encoding="utf-8") as f:
            f.write(render.plan_svg(p))
        print(f"\n  chart → {a.svg}")


def cmd_gpus(_) -> None:
    print(f"  {'key':<10} {'name':<22} {'watts':>6} {'TFLOPS':>7}")
    for k, (name, w, tf) in GPUS.items():
        print(f"  {k:<10} {name:<22} {w:>6} {tf:>7}")


def cmd_grids(_) -> None:
    print(f"  {'key':<6} {'grid':<16} {'gCO2e/kWh':>9}")
    for k, (name, g) in sorted(GRIDS.items(), key=lambda kv: kv[1][1]):
        print(f"  {k:<6} {name:<16} {g:>9}  {'█' * round(g / 30)}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        prog="lowtide",
        description="Estimate the footprint of AI workloads and run them when the grid is cleanest.")
    ap.add_argument("--version", action="version", version=f"lowtide {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("estimate", help="energy, carbon and water for a workload")
    add_workload(e)
    e.add_argument("--grid", default="us", choices=GRIDS, metavar="GRID",
                   help="grid region (default: us; see `lowtide grids`)")
    e.add_argument("--intensity", type=float, help="override grid intensity, gCO2e/kWh")
    e.add_argument("--wue", type=float, default=DEFAULT_WUE,
                   help=f"litres of cooling water per kWh (default: {DEFAULT_WUE})")
    e.add_argument("--compare", action="store_true", help="show the same job on every grid")
    e.add_argument("--format", choices=("text", "md", "json"), default="text",
                   help="md prints a footprint card for model cards")
    e.set_defaults(fn=cmd_estimate)

    s = sub.add_parser("schedule", help="find the cleanest time to run a job")
    src = s.add_mutually_exclusive_group(required=True)
    src.add_argument("--csv", help="timestamp,gCO2e/kWh time series")
    src.add_argument("--uk", action="store_true", help="live 48 h forecast for Great Britain")
    s.add_argument("--region", type=int, help="with --uk: DNO region id 1-17 (e.g. 13 = London)")
    s.add_argument("--duration", type=float, help="job length in hours")
    s.add_argument("--deadline", type=float, help="job must finish within this many hours")
    s.add_argument("--interruptible", action="store_true",
                   help="job can pause and resume (checkpointed), pick the cleanest slots")
    s.add_argument("--kwh", type=float, help="job energy, to report kg CO2e saved")
    s.add_argument("--svg", help="write a chart of the forecast and chosen window")
    add_workload(s)
    s.set_defaults(fn=cmd_schedule)

    sub.add_parser("gpus", help="list known accelerators").set_defaults(fn=cmd_gpus)
    sub.add_parser("grids", help="list grid intensities").set_defaults(fn=cmd_grids)

    a = ap.parse_args(argv)
    try:
        a.fn(a)
    except (ValueError, OSError) as err:
        sys.exit(f"lowtide: {err}")
