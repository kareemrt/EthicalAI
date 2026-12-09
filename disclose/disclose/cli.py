"""Command line: `disclose scan`, `disclose label`, `disclose types`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, containers, report, xmp
from .signals import AI_TYPES, CONFLICT, NO_SIGNAL, NOT_AI, SOURCE_TYPES, UNLABELLED, Finding, inspect

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.rglob("*") if f.suffix.lower() in IMAGE_EXTS)
        elif p.exists():
            files.append(p)
        else:
            raise FileNotFoundError(f"no such file or directory: {p}")
    return files


def failures(findings: list[Finding], expect_ai: bool) -> set[str]:
    """Files that must not be published as-is."""
    bad = {UNLABELLED, CONFLICT} | ({NO_SIGNAL, NOT_AI} if expect_ai else set())
    return {f.path for f in findings if f.verdict in bad}


def cmd_scan(args) -> int:
    findings = [inspect(str(f), containers.read(f.read_bytes())) for f in collect(args.paths)]
    failed = failures(findings, args.expect_ai)
    if args.json:
        print(report.as_json(findings, failed))
    else:
        print(report.text(findings, failed, args.verbose, report.use_colour()))
    if args.markdown:
        Path(args.markdown).write_text(report.markdown(findings, failed), encoding="utf-8")
    return 2 if failed else 0


def cmd_label(args) -> int:
    if args.output and len(args.files) > 1:
        raise ValueError("--output works with a single file; use --in-place for many")
    for src in map(Path, args.files):
        data = src.read_bytes()
        meta = containers.read(data)
        if meta.c2pa and not args.force:
            print(f"skip  {src}: has a C2PA manifest; editing would break its signature "
                  "(re-sign with your C2PA tool, or pass --force)", file=sys.stderr)
            continue
        new = containers.write_xmp(data, xmp.labelled(meta.xmp, args.type, args.tool))
        dest = src if args.in_place else Path(args.output or src.with_name(f"{src.stem}.labelled{src.suffix}"))
        dest.write_bytes(new)
        print(f"label {dest}: {args.type} ({SOURCE_TYPES[args.type]})")
    return 0


def cmd_types(_args) -> int:
    for name, meaning in SOURCE_TYPES.items():
        print(f"  {'AI ' if name in AI_TYPES else '   '} {name:<38} {meaning}")
    return 0


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="disclose", description="Check and add machine-readable AI labels on images.")
    ap.add_argument("--version", action="version", version=f"disclose {__version__}")
    sub = ap.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="report whether images carry honest AI labels")
    scan.add_argument("paths", nargs="+", help="image files or folders (searched recursively)")
    scan.add_argument("--expect-ai", action="store_true", help="every file is AI-made: unlabelled-looking files fail too")
    scan.add_argument("-v", "--verbose", action="store_true", help="show the evidence behind each verdict")
    scan.add_argument("--json", action="store_true", help="print JSON instead of a table")
    scan.add_argument("--markdown", metavar="FILE", help="also write a Markdown report (an audit record)")
    scan.set_defaults(run=cmd_scan)

    label = sub.add_parser("label", help="embed an IPTC Digital Source Type label (PNG, JPEG)")
    label.add_argument("files", nargs="+")
    label.add_argument("--type", default="trainedAlgorithmicMedia", choices=SOURCE_TYPES, metavar="TYPE",
                       help="source type (default: trainedAlgorithmicMedia; see `disclose types`)")
    label.add_argument("--tool", help="name of the AI system used, e.g. 'Stable Diffusion XL'")
    where = label.add_mutually_exclusive_group()
    where.add_argument("-o", "--output", help="write here (default: NAME.labelled.EXT)")
    where.add_argument("--in-place", action="store_true", help="overwrite the original file")
    label.add_argument("--force", action="store_true", help="edit files even if they carry a C2PA manifest")
    label.set_defaults(run=cmd_label)

    sub.add_parser("types", help="list Digital Source Type codes").set_defaults(run=cmd_types)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError) as err:
        print(f"disclose: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
