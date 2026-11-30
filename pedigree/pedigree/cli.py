"""Command line: `pedigree MANIFEST [options]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, report
from .audit import LEVELS, Policy, audit
from .licenses import KNOWN
from .manifest import load


def _optout(path: str | None) -> frozenset:
    if not path:
        return frozenset()
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    return frozenset(l.split("#")[0].strip().lower().removeprefix("www.")
                     for l in lines if l.split("#")[0].strip())


def _license_table() -> str:
    yn = lambda b: "yes" if b else " - "
    rows = [f"{'id':<14} {'commercial':>10} {'derivs':>7} {'credit':>7} {'share-alike':>11}"]
    for l in KNOWN.values():
        rows.append(f"{l.id:<14} {yn(l.commercial):>10} {yn(l.derivatives):>7} "
                    f"{yn(l.attribution):>7} {yn(l.share_alike):>11}")
    rows.append("\nCreative Commons strings (any version/spelling) are parsed by element: BY, NC, ND, SA.")
    return "\n".join(rows)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="pedigree",
        description="Audit the licenses, consent and opt-outs behind AI training data.")
    p.add_argument("manifest", nargs="?", help="CSV, TSV, JSON or JSONL listing your data sources")
    p.add_argument("--use", choices=("commercial", "research"), default="commercial",
                   help="intended use of the trained model (default: commercial)")
    p.add_argument("--ship", choices=("model", "dataset"), default="model",
                   help="what you will release: the model, or the dataset itself (default: model)")
    p.add_argument("--optout", metavar="FILE", help="domains that opted out of AI training, one per line")
    p.add_argument("--json", action="store_true", help="print machine-readable JSON")
    p.add_argument("-v", "--verbose", action="store_true", help="also list records that pass")
    p.add_argument("--attribution", metavar="FILE", help="write ATTRIBUTION markdown")
    p.add_argument("--clean", metavar="FILE", help="write a CSV of usable records only")
    p.add_argument("--strict", action="store_true", help="with --clean, also drop 'warn' records")
    p.add_argument("--svg", metavar="FILE", help="write an SVG summary card")
    p.add_argument("--fail-on", choices=LEVELS[1:] + ("never",), default="block",
                   help="exit 1 if any record reaches this level (default: block)")
    p.add_argument("--licenses", action="store_true", help="show the license matrix and exit")
    p.add_argument("--version", action="version", version=f"pedigree {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.licenses:
        print(_license_table())
        return 0
    if not args.manifest:
        build_parser().print_usage(sys.stderr)
        return 2
    try:
        records = load(args.manifest)
        policy = Policy(args.use, args.ship, _optout(args.optout))
    except (OSError, ValueError) as e:
        print(f"pedigree: {e}", file=sys.stderr)
        return 2

    results = audit(records, policy)
    print(report.as_json(results, policy) if args.json
          else report.text(results, policy, args.verbose, report.use_color()))

    note = (lambda m: print(m, file=sys.stderr)) if args.json else print
    if args.attribution:
        Path(args.attribution).write_text(report.attribution(results), encoding="utf-8")
        note(f"  wrote {args.attribution}")
    if args.clean:
        n = report.write_clean(results, args.clean, allow_warn=not args.strict)
        note(f"  wrote {args.clean} ({n} of {len(results)} records)")
    if args.svg:
        Path(args.svg).write_text(report.svg_card(results, policy, Path(args.manifest).stem), encoding="utf-8")
        note(f"  wrote {args.svg}")

    if args.fail_on == "never":
        return 0
    threshold = LEVELS.index(args.fail_on)
    return int(any(LEVELS.index(r.verdict) >= threshold for r in results))
