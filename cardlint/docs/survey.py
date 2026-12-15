"""Lint the N most-downloaded Hugging Face models and chart rubric coverage.

    python docs/survey.py --top 50      # writes docs/survey.svg and docs/survey.json

Needs network access. Results change as the Hub changes; the chart is stamped with the date.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cardlint import lint, parse  # noqa: E402
from cardlint.cli import HF_RAW  # noqa: E402

HERE = Path(__file__).parent
API = "https://huggingface.co/api/models?sort=downloads&direction=-1&limit={}"
# Status palette: good / warning / critical. Each ships with a text label in the legend.
COLOURS = {"pass": "#0aac23", "weak": "#fbb315", "open": "#dc3c3d"}


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def survey(top: int) -> dict:
    ids = [m["id"] for m in json.loads(fetch(API.format(top)))]
    reports = []
    for mid in ids:
        try:
            reports.append(lint(parse(fetch(HF_RAW.format(mid)), f"hf:{mid}")))
        except OSError as err:
            print(f"skip {mid}: {err}", file=sys.stderr)
    checks = reports[0].results if reports else []
    rows = []
    for i, r0 in enumerate(checks):
        statuses = [rep.results[i].status for rep in reports]
        rows.append({"title": r0.check.title,
                     "pass": statuses.count("pass"), "weak": statuses.count("weak"),
                     "open": len(statuses) - statuses.count("pass") - statuses.count("weak")})
    scores = sorted(rep.score for rep in reports)
    return {"date": dt.date.today().isoformat(), "n": len(reports), "rows": rows,
            "median": scores[len(scores) // 2] if scores else 0,
            "cards": {rep.card.source: rep.score for rep in reports}}


def chart(data: dict) -> str:
    """100%-stacked horizontal bars, one per check, sorted by pass rate."""
    rows = sorted(data["rows"], key=lambda r: (r["pass"], r["weak"]), reverse=True)
    n, left, width, top, step, bar = data["n"], 272, 300, 92, 30, 14
    w, h = left + width + 70, top + step * len(rows) + 20
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
           f'font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" role="img" '
           f'aria-label="What the {n} most-downloaded Hugging Face model cards disclose">',
           f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="12" fill="#ffffff" stroke="#d0d7de"/>',
           f'<text x="24" y="34" font-size="16" font-weight="700" fill="#1f2328">'
           f'What the {n} most-downloaded Hugging Face model cards disclose</text>',
           f'<text x="24" y="54" font-size="12" fill="#656d76">cardlint survey · {data["date"]} · '
           f'median score {data["median"]}/100 · label = cards that pass</text>']
    x = 24
    for key, label in (("pass", "Pass"), ("weak", "Weak / passing mention"), ("open", "Missing or template filler")):
        out += [f'<rect x="{x}" y="64" width="10" height="10" rx="2" fill="{COLOURS[key]}"/>',
                f'<text x="{x + 15}" y="73" font-size="11" fill="#656d76">{label}</text>']
        x += 15 + 6.2 * len(label) + 16
    for i, r in enumerate(rows):
        y = top + i * step
        out.append(f'<text x="{left - 12}" y="{y + bar - 3}" font-size="13" text-anchor="end" '
                   f'fill="#1f2328">{escape(r["title"])}</text>')
        x, segs = left, [(k, r[k]) for k in ("pass", "weak", "open") if r[k]]
        for j, (key, count) in enumerate(segs):
            seg = width * count / n
            gap = 2 if j < len(segs) - 1 else 0  # 2px surface gap between segments
            out.append(f'<rect x="{x:.1f}" y="{y}" width="{max(seg - gap, 1):.1f}" height="{bar}" '
                       f'rx="3" fill="{COLOURS[key]}"><title>{escape(r["title"])}: '
                       f'{count} of {n} {key}</title></rect>')
            x += seg
        out.append(f'<text x="{left + width + 10}" y="{y + bar - 3}" font-size="12" '
                   f'fill="#1f2328">{round(100 * r["pass"] / n)}%</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=50)
    data = survey(ap.parse_args().top)
    (HERE / "survey.json").write_text(json.dumps(data, indent=2) + "\n")
    (HERE / "survey.svg").write_text(chart(data))
    print(f"{data['n']} cards, median {data['median']}")
    for r in data["rows"]:
        print(f"  {r['title']:<36} pass {r['pass']:>3}  weak {r['weak']:>3}  open {r['open']:>3}")
