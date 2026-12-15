"""Command line: cardlint CARD [CARD ...] [options]

A CARD is a Markdown file, a directory (every *.md inside), `-` for stdin,
or `hf:owner/model` to fetch a card from the Hugging Face Hub.
"""
from __future__ import annotations

import argparse
import sys
import urllib.request
from pathlib import Path

from . import __version__, render
from .parse import parse
from .score import lint

HF_RAW = "https://huggingface.co/{}/raw/main/README.md"


def load(target: str):
    """Yield (source, text) pairs for one CLI argument."""
    if target == "-":
        yield "stdin", sys.stdin.read()
    elif target.startswith("hf:"):
        with urllib.request.urlopen(HF_RAW.format(target[3:]), timeout=20) as resp:
            yield target, resp.read().decode("utf-8", "replace")
    elif Path(target).is_dir():
        for path in sorted(Path(target).rglob("*.md")):
            yield str(path), path.read_text(encoding="utf-8", errors="replace")
    else:
        yield target, Path(target).read_text(encoding="utf-8", errors="replace")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="cardlint", description="Lint AI model cards for responsible disclosure.")
    ap.add_argument("cards", nargs="+", metavar="CARD", help="file, directory, '-' (stdin) or hf:owner/model")
    ap.add_argument("-f", "--format", choices=("text", "md", "json"), default="text")
    ap.add_argument("--summary", action="store_true", help="one line per card")
    ap.add_argument("--svg", metavar="PATH", help="write an SVG scorecard (first card)")
    ap.add_argument("--fail-under", type=int, metavar="N", help="exit 1 if any card scores below N")
    ap.add_argument("--no-color", action="store_true")
    ap.add_argument("-V", "--version", action="version", version=f"cardlint {__version__}")
    args = ap.parse_args(argv)

    reports = []
    try:
        for target in args.cards:
            reports += [lint(parse(text, source)) for source, text in load(target)]
    except (OSError, ValueError) as err:
        print(f"cardlint: {err}", file=sys.stderr)
        return 2
    if not reports:
        print("cardlint: no Markdown files found", file=sys.stderr)
        return 2

    if args.format == "json":
        print(render.to_json(reports))
    elif args.summary:
        print(render.summary(reports))
    elif args.format == "md":
        print("\n".join(render.markdown(r) for r in reports))
    else:
        color = sys.stdout.isatty() and not args.no_color
        print("\n\n".join(render.text(r, color) for r in reports))

    if args.svg:
        Path(args.svg).write_text(render.svg(reports[0]), encoding="utf-8")

    if args.fail_under is not None and any(r.score < args.fail_under for r in reports):
        return 1
    return 0
