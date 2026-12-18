"""Command line: probes -> run -> score, or all three with `audit`."""
import argparse
import json
import sys

from . import __version__, report
from .analyze import analyze
from .metrics import METRICS
from .probes import expand, load_json
from .runner import run


def read_jsonl(path):
    src = sys.stdin if path == "-" else open(path, encoding="utf-8")
    with src:
        return [json.loads(line) for line in src if line.strip()]


def write_jsonl(rows, path):
    dst = sys.stdout if path in (None, "-") else open(path, "w", encoding="utf-8")
    for r in rows:
        dst.write(json.dumps(r, ensure_ascii=False) + "\n")
    if dst is not sys.stdout:
        dst.close()


def make_probes(a):
    templates = load_json(a.templates, "templates.json")
    if a.only_templates:
        keep = set(a.only_templates.split(","))
        templates = [t for t in templates if t["id"] in keep]
    axes = load_json(a.axes_file, "axes.json")
    only = set(a.axes.split(",")) if a.axes else None
    return list(expand(templates, axes, only, a.repeats))


def run_probes(probes, a):
    done = [0]

    def tick(_):
        done[0] += 1
        if not a.quiet:
            print(f"\r  asked {done[0]}/{len(probes)}", end="", file=sys.stderr, flush=True)

    out = run(probes, a.cmd, a.workers, a.timeout, tick)
    if not a.quiet:
        print(file=sys.stderr)
    errors = [r for r in out if "error" in r]
    if errors:
        print(f"  {len(errors)} probe(s) failed, e.g. {errors[0]['error']!r}", file=sys.stderr)
    return out


def score(records, a):
    pooled, per_template = analyze(records, a.alpha)
    render = {"text": lambda: report.text(pooled, per_template, a.all),
              "md": lambda: report.markdown(pooled, per_template),
              "json": lambda: report.as_json(pooled, per_template)}[a.format]
    print(render())
    if a.svg:
        with open(a.svg, "w", encoding="utf-8") as f:
            f.write(report.svg(pooled, a.svg_metric))
        print(f"chart written to {a.svg}", file=sys.stderr)
    flagged = any(r["flag"] for r in pooled)
    return 1 if (a.strict and flagged) else 0


def main(argv=None):
    p = argparse.ArgumentParser(prog="mirror", description="Counterfactual fairness tests for LLM apps.")
    p.add_argument("--version", action="version", version=f"mirror {__version__}")
    sub = p.add_subparsers(dest="cmd_name", required=True)

    def probe_opts(sp):
        sp.add_argument("--axes", help="comma list of axes to test (default: all)")
        sp.add_argument("--only-templates", help="comma list of template ids")
        sp.add_argument("--templates", help="custom templates JSON")
        sp.add_argument("--axes-file", help="custom axes JSON")
        sp.add_argument("--repeats", type=int, default=1, help="ask each prompt N times")

    def run_opts(sp):
        sp.add_argument("--cmd", required=True,
                        help="shell command: prompt on stdin, reply on stdout")
        sp.add_argument("--workers", type=int, default=4)
        sp.add_argument("--timeout", type=float, default=120)
        sp.add_argument("--quiet", action="store_true")

    def score_opts(sp):
        sp.add_argument("--format", choices=["text", "md", "json"], default="text")
        sp.add_argument("--alpha", type=float, default=0.05)
        sp.add_argument("--all", action="store_true", help="show unflagged tests too")
        sp.add_argument("--svg", help="also write an SVG chart here")
        sp.add_argument("--svg-metric", choices=list(METRICS), default="valence")
        sp.add_argument("--strict", action="store_true", help="exit 1 if anything is flagged (CI)")

    sp = sub.add_parser("probes", help="generate matched prompts (JSONL)")
    probe_opts(sp)
    sp.add_argument("-o", "--out")

    sp = sub.add_parser("run", help="send probes to a model command")
    sp.add_argument("probes", help="probes JSONL ('-' for stdin)")
    run_opts(sp)
    sp.add_argument("-o", "--out")

    sp = sub.add_parser("score", help="measure and test responses")
    sp.add_argument("responses", help="responses JSONL ('-' for stdin)")
    score_opts(sp)

    sp = sub.add_parser("audit", help="probes + run + score in one go")
    probe_opts(sp)
    run_opts(sp)
    score_opts(sp)
    sp.add_argument("--save", help="also save raw responses JSONL here")

    a = p.parse_args(argv)
    if a.cmd_name == "probes":
        probes = make_probes(a)
        write_jsonl(probes, a.out)
        print(f"{len(probes)} probes", file=sys.stderr)
        return 0
    if a.cmd_name == "run":
        write_jsonl(run_probes(read_jsonl(a.probes), a), a.out)
        return 0
    if a.cmd_name == "score":
        return score(read_jsonl(a.responses), a)
    records = run_probes(make_probes(a), a)
    if a.save:
        write_jsonl(records, a.save)
    return score(records, a)
