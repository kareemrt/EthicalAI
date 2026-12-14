"""Command line: python -m secondlook "message"  |  -f file.txt  |  stdin."""

import argparse
import json
import sys

from .engine import analyze

COLORS = {"low": "32", "caution": "33", "high": "31"}
ICONS = {"low": "o", "caution": "!", "high": "X"}


def paint(text, code, on):
    return f"\033[{code}m{text}\033[0m" if on else text


def highlight(text, findings, on):
    """Underline every piece of evidence in the original message."""
    spans = sorted({(e["start"], e["end"]) for f in findings for e in f["evidence"]})
    out, pos = [], 0
    for s, e in spans:
        if s < pos:
            continue
        out += [text[pos:s], paint(text[s:e], "1;4", on) if on else f"[{text[s:e]}]"]
        pos = e
    return "".join(out + [text[pos:]])


def render(text, report, color):
    lvl = report["level"]
    v = report["verdict"]
    lines = [
        paint(f"[{ICONS[lvl]}] {v['title'].upper()}  (score {report['score']})", "1;" + COLORS[lvl], color),
        v["message"],
        "",
    ]
    if report["findings"]:
        lines += [paint("Message", "1", color), "  " + highlight(text, report["findings"], color).replace("\n", "\n  "), ""]
        lines.append(paint("Why", "1", color))
        for f in report["findings"]:
            quotes = ", ".join(f'"{e["text"]}"' for e in f["evidence"])
            lines += [
                f"  {paint('+' + str(f['weight']), COLORS['caution'], color)} {f['title']}  ({f['category_label']}: {quotes})",
                f"     {f['why']}",
                f"     -> {f['advice']}",
            ]
        if report["combo"]:
            lines += [f"  {paint('+bonus', COLORS['caution'], color)} {report['combo']}"]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="secondlook", description="Check a message for common scam tactics, offline.")
    ap.add_argument("message", nargs="?", help="message text (omit to read stdin)")
    ap.add_argument("-f", "--file", help="read the message from a file")
    ap.add_argument("--json", action="store_true", help="print the full report as JSON")
    ap.add_argument("--no-color", action="store_true", help="disable ANSI colors")
    args = ap.parse_args(argv)

    if args.file:
        with open(args.file, encoding="utf-8") as fh:
            text = fh.read()
    elif args.message is not None:
        text = args.message
    elif not sys.stdin.isatty():
        text = sys.stdin.read()
    else:
        ap.error("give a message, -f FILE, or pipe text on stdin")

    report = analyze(text)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(render(text, report, color=sys.stdout.isatty() and not args.no_color))
    return 0


if __name__ == "__main__":
    sys.exit(main())
