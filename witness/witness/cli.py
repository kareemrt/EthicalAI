"""Command line: witness verify | anchor | oversight | prove."""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import __version__
from .chain import matches, read, verify
from .oversight import DEFAULT_ADVERSE, analyze

USE_COLOR = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if USE_COLOR else text


def ok(t): return _c(t, "32")
def bad(t): return _c(t, "31")
def warn(t): return _c(t, "33")
def dim(t): return _c(t, "2")


def _key(args) -> str | None:
    return os.environ.get(args.key_env) or None


# ── commands ─────────────────────────────────────────────────────────────

def cmd_verify(args) -> int:
    rep = verify(args.log, key=_key(args), anchors=args.anchor or [])
    if args.json:
        print(json.dumps({"ok": rep.ok, "entries": rep.entries, "anchor": rep.anchor,
                          "problems": [str(p) for p in rep.problems],
                          "warnings": [str(w) for w in rep.warnings]}, indent=2))
        return 0 if rep.ok else 1

    if rep.ok:
        print(ok("✔ intact") + f"  {rep.entries} entries, chain unbroken")
        print(dim(f"  anchor {rep.anchor}"))
    else:
        first = rep.problems[0]
        print(bad("✘ tampered") + f"  {len(rep.problems)} problem(s) in {rep.entries} entries")
        print(f"  first break at {bad(str(first))}")
        for p in rep.problems[1:args.max]:
            print(dim(f"  · {p}"))
        if len(rep.problems) > args.max:
            print(dim(f"  … {len(rep.problems) - args.max} more"))
    for w in rep.warnings[:args.max]:
        print(warn(f"  ! {w}"))
    if not _key(args):
        print(dim(f"  note: no key in ${args.key_env}; plain SHA-256 detects edits but not a full rewrite"))
    return 0 if rep.ok else 1


def cmd_anchor(args) -> int:
    rep = verify(args.log, key=_key(args))
    if not rep.ok:
        print(bad("refusing to anchor a broken chain — run `witness verify` first"), file=sys.stderr)
        return 1
    print(rep.anchor)
    return 0


def cmd_oversight(args) -> int:
    entries = [e for _, e, _ in read(args.log) if e]
    adverse = [a.strip() for a in args.adverse.split(",") if a.strip()]
    stats = analyze(entries, adverse)
    if args.json:
        print(json.dumps([s.as_dict() for s in stats], indent=2))
        return 1 if any(s.flags for s in stats) else 0

    head = f"{'model':<18}{'decisions':>10}{'reviewed':>10}{'overrides':>11}{'median review':>15}"
    print(head + "\n" + dim("─" * len(head)))
    for s in stats:
        med = "—" if s.median_review is None else f"{s.median_review:.0f}s"
        print(f"{s.model[:17]:<18}{s.decisions:>10}{s.coverage:>10.0%}"
              f"{s.override_rate:>11.1%}{med:>15}")
    print()
    flagged = [s for s in stats if s.flags]
    if not flagged:
        print(ok("✔ no oversight red flags"))
    for s in flagged:
        for f in s.flags:
            print(warn("⚠ ") + f"{s.model}: {f}")
    return 1 if flagged else 0


def cmd_prove(args) -> int:
    try:
        value = json.loads(args.value)
    except json.JSONDecodeError:
        value = args.value
    for _, entry, _ in read(args.log):
        if entry and entry.get("seq") == args.seq:
            if matches(entry, args.field, value, _key(args)):
                print(ok("✔ match") + f"  seq {args.seq} sealed this exact `{args.field}`")
                return 0
            print(bad("✘ no match") + f"  seq {args.seq} did not seal this `{args.field}`")
            return 1
    print(bad(f"seq {args.seq} not found"), file=sys.stderr)
    return 2


# ── wiring ───────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="witness",
                                description="Tamper-evident audit trails for AI decisions.")
    p.add_argument("--version", action="version", version=f"witness {__version__}")
    p.add_argument("--key-env", default="WITNESS_KEY", metavar="VAR",
                   help="environment variable holding the HMAC key (default: WITNESS_KEY)")
    sub = p.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("verify", help="check the chain for edits, deletions and reordering")
    v.add_argument("log")
    v.add_argument("--anchor", action="append", metavar="SEQ:HASH",
                   help="previously published anchor that must still match (repeatable)")
    v.add_argument("--max", type=int, default=10, help="problems to list (default 10)")
    v.add_argument("--json", action="store_true")
    v.set_defaults(fn=cmd_verify)

    a = sub.add_parser("anchor", help="print SEQ:HASH of the latest entry, to publish elsewhere")
    a.add_argument("log")
    a.set_defaults(fn=cmd_anchor)

    o = sub.add_parser("oversight", help="measure real human review per model")
    o.add_argument("log")
    o.add_argument("--adverse", default=",".join(DEFAULT_ADVERSE),
                   help="comma-separated decisions that harm the subject")
    o.add_argument("--json", action="store_true")
    o.set_defaults(fn=cmd_oversight)

    r = sub.add_parser("prove", help="show a value is exactly what an entry sealed")
    r.add_argument("log")
    r.add_argument("--seq", type=int, required=True)
    r.add_argument("--field", required=True)
    r.add_argument("--value", required=True, help="JSON (or plain string) of the original value")
    r.set_defaults(fn=cmd_prove)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (OSError, ValueError) as e:
        print(bad(f"error: {e}"), file=sys.stderr)
        return 2
