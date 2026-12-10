"""Command-line interface: `python -m cleanroom BENCHMARK CORPUS... [options]`."""

import argparse
import sys

from . import __version__, benchmark, inflation, report
from .scan import CLEAN_BELOW, DIRTY_FROM, scan


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cleanroom",
        description="Find benchmark items that leaked into a training corpus, "
                    "and measure how much they inflate a model's score.")
    p.add_argument("benchmark", help="benchmark file (.jsonl or one item per line)")
    p.add_argument("corpus", nargs="+", help="corpus files or directories (.txt, .md, .jsonl, .gz)")

    m = p.add_argument_group("matching")
    m.add_argument("-n", "--ngram", type=int, default=13, help="n-gram size in words (default 13)")
    m.add_argument("--field", action="append", help="benchmark JSON field(s) to check; repeatable")
    m.add_argument("--id-field", default="id", help="benchmark JSON id field (default: id)")
    m.add_argument("--corpus-field", default="text", help="text field in .jsonl corpus files")
    m.add_argument("--min-tokens", type=int, default=8, help="skip items shorter than this (default 8)")
    m.add_argument("--clean-below", type=float, default=CLEAN_BELOW, help="overlap under this is clean (default 0.2)")
    m.add_argument("--dirty-from", type=float, default=DIRTY_FROM, help="overlap from this is contaminated (default 0.8)")

    s = p.add_argument_group("score inflation")
    s.add_argument("--scores", help="per-item model scores (.jsonl or .csv) to compare clean vs. leaked")
    s.add_argument("--score-field", default="correct", help="score column/field (default: correct)")

    o = p.add_argument_group("output")
    o.add_argument("--format", choices=("text", "markdown", "json"), default="text")
    o.add_argument("--top", type=int, default=10, help="how many exposed items to list")
    o.add_argument("--write-clean", metavar="PATH", help="write the clean items to PATH (same format as input)")
    o.add_argument("--fail-over", type=float, metavar="FRAC",
                   help="exit 1 if the contaminated share exceeds FRAC (for CI)")
    p.add_argument("--version", action="version", version=f"cleanroom {__version__}")
    return p


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        items = benchmark.load(a.benchmark, a.field, a.id_field)
    except (OSError, ValueError) as e:
        print(f"cleanroom: {e}", file=sys.stderr)
        return 2
    index = benchmark.Index(items, a.ngram, a.min_tokens)
    rep = scan(index, a.corpus, a.corpus_field, a.clean_below, a.dirty_from, a.ngram)

    infl = None
    if a.scores:
        infl = inflation.compare(rep, inflation.load_scores(a.scores, a.id_field, a.score_field))

    if a.format == "json":
        print(report.as_json(rep, a.benchmark, infl))
    elif a.format == "markdown":
        print(report.markdown(rep, a.benchmark, infl, a.top))
    else:
        print(report.text(rep, a.benchmark, infl, a.top))

    if a.write_clean:
        with open(a.write_clean, "w", encoding="utf-8") as f:
            for item, finding in zip(items, rep.findings):
                if finding.verdict == "clean":
                    f.write(item.raw + "\n")
        print(f"\nwrote {rep.counts['clean']} clean items to {a.write_clean}", file=sys.stderr)

    share = rep.counts["contaminated"] / max(len(items), 1)
    return 1 if a.fail_over is not None and share > a.fail_over else 0
