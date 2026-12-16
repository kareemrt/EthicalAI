"""Command-line interface: `appeal rights | show | letter | track | page`."""
from __future__ import annotations

import argparse
import os
import re
import sys
import textwrap
from datetime import date
from pathlib import Path

from . import __version__, ledger, page
from .letter import Case, render
from .rights import catalogue, clock_text, get, match

TTY = sys.stdout.isatty() and not os.environ.get("NO_COLOR")


def style(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if TTY else text


bold = lambda s: style(s, "1")          # noqa: E731
dim = lambda s: style(s, "2")           # noqa: E731
red = lambda s: style(s, "31")          # noqa: E731


def wrap(text: str, indent: str = "  ") -> str:
    return textwrap.fill(text, 88, initial_indent=indent, subsequent_indent=indent)


def you(text: str) -> str:
    """Catalogue text is written for the letter ("my"); address the reader instead."""
    return re.sub(r"\bmy\b", "your", text)


def day(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a YYYY-MM-DD date")


# --- commands ---------------------------------------------------------------

def cmd_rights(args) -> int:
    regions = catalogue()["regions"]
    hits = match(args.where, args.about)
    if not hits:
        print("No rights in the catalogue match. Try a broader --where, or see `appeal rights`.")
        return 1
    for r in hits:
        print(f"{bold(r['id']):<28} {r['title']}")
        print(dim(f"{'':<29}{regions[r['region']]} · reply within {clock_text(r)}"
                  f"{'' if r['clock']['statutory'] else ' (suggested)'}"))
    print(dim("\nDetails: appeal show <id>    Draft: appeal letter <id> --org ... --decision ..."))
    return 0


def cmd_show(args) -> int:
    r = get(args.id)
    print(bold(f"{r['title']}  [{r['id']}]"))
    print(dim(catalogue()["regions"][r["region"]] + " · " + ", ".join(r["domains"]).replace("*", "any decision")))
    for heading, body in (
        ("Use when", r["when"]),
        ("Law", r["law"]),
        ("Legal basis (as cited in the letter)", r["basis"]),
        ("Response clock", r["clock"]["label"] + ("" if r["clock"]["statutory"] else " (not set by law)")),
        ("Your own deadline", r.get("your_deadline")),
        ("If ignored, you may", f"{you(r['escalate'])} {r['escalate_link']}"),
        ("Note", r.get("notes")),
    ):
        if body:
            print(f"\n{bold(heading)}\n{wrap(body)}")
    print(f"\n{bold('Sources')}")
    for s in r["sources"]:
        print(f"  {s}")
    return 0


def cmd_letter(args) -> int:
    right = get(args.id)
    case = Case(org=args.org, decision=args.decision, sent=args.sent, ref=args.ref or "",
                statement=args.statement or "",
                **{k: v for k, v in (("name", args.name), ("contact", args.contact),
                                     ("decision_date", args.date)) if v})
    text = render(right, case)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Wrote {args.output}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    if args.track:
        entry = ledger.add(right["id"], args.org, args.sent, args.ledger)
        print(f"Tracking as #{entry['n']}, reply due {entry['due']}", file=sys.stderr)
    return 0


def cmd_track(args) -> int:
    if args.action == "add":
        if not (args.id and args.org):
            sys.exit("usage: appeal track add <id> --org NAME [--sent YYYY-MM-DD]")
        e = ledger.add(args.id, args.org, args.sent, args.ledger)
        print(f"Added #{e['n']}: {e['org']} ({e['right']}), reply due {e['due']}")
        return 0
    if args.action == "close":
        if not (args.id or "").isdigit():
            sys.exit("usage: appeal track close <number>")
        e = ledger.close(int(args.id), args.today, args.ledger)
        print(f"Closed #{e['n']}: {e['org']}")
        return 0

    entries = ledger.load(args.ledger)
    if not entries:
        print("No requests tracked yet. Add one with `appeal letter ... --track`.")
        return 0
    overdue = 0
    print(dim(f"{'#':>3}  {'status':<9} {'due':<11} {'':<14} {'organisation':<22} right"))
    for e in entries:
        state, days = ledger.status(e, args.today)
        when = ("" if state == "closed" else
                f"{-days}d overdue" if days < 0 else "due today" if days == 0 else f"{days}d left")
        line = f"{e['n']:>3}  {state:<9} {e['due']:<11} {when:<14} {e['org'][:22]:<22} {e['right']}"
        if state == "overdue":
            overdue += 1
            print(red(line))
            print(dim(f"{'':<5}next step: {you(get(e['right'])['escalate'])}"))
        else:
            print(dim(line) if state == "closed" else line)
    return 2 if overdue and args.strict else 0


def cmd_page(args) -> int:
    Path(args.output).write_text(page.build(), encoding="utf-8")
    print(f"Wrote {args.output}. Open it in any browser; it works offline.")
    return 0


# --- parser -----------------------------------------------------------------

def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="appeal",
        description="Contest automated decisions: find your rights, draft the request, track the deadline.",
        epilog="A drafting aid, not legal advice.")
    p.add_argument("--version", action="version", version=f"appeal {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    regions, domains = list(catalogue()["regions"]), catalogue()["domains"]

    s = sub.add_parser("rights", help="list rights that apply to your situation")
    s.add_argument("--where", choices=regions, help="where you are (e.g. eu, uk, us-ca)")
    s.add_argument("--about", choices=domains, help="what kind of decision")
    s.set_defaults(fn=cmd_rights)

    s = sub.add_parser("show", help="explain one right in detail")
    s.add_argument("id")
    s.set_defaults(fn=cmd_show)

    s = sub.add_parser("letter", help="draft a request letter")
    s.add_argument("id")
    s.add_argument("--org", required=True, help="organisation that made the decision")
    s.add_argument("--decision", required=True, help='what they did, e.g. "declined my loan application"')
    s.add_argument("--date", help="when the decision was made (free text)")
    s.add_argument("--name"), s.add_argument("--contact"), s.add_argument("--ref")
    s.add_argument("--statement", help="your point of view: why the decision is wrong")
    s.add_argument("--sent", type=day, default=date.today(), help="date you send it (default today)")
    s.add_argument("-o", "--output", help="write to a file instead of stdout")
    s.add_argument("--track", action="store_true", help="also add it to your ledger")
    s.set_defaults(fn=cmd_letter)

    s = sub.add_parser("track", help="see which replies are due or overdue")
    s.add_argument("action", nargs="?", choices=["list", "add", "close"], default="list")
    s.add_argument("id", nargs="?", help="right id (add) or request number (close)")
    s.add_argument("--org")
    s.add_argument("--sent", type=day, default=date.today())
    s.add_argument("--today", type=day, default=date.today(), help=argparse.SUPPRESS)
    s.add_argument("--strict", action="store_true", help="exit 2 if anything is overdue (for cron)")
    s.set_defaults(fn=cmd_track)

    s = sub.add_parser("page", help="build the offline web page")
    s.add_argument("-o", "--output", default="appeal.html")
    s.set_defaults(fn=cmd_page)

    for s in sub.choices.values():
        s.add_argument("--ledger", type=Path, default=ledger.DEFAULT, help=argparse.SUPPRESS)
    return p


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return args.fn(args)
    except KeyError as err:
        print(f"appeal: {err.args[0]}", file=sys.stderr)
        return 1
