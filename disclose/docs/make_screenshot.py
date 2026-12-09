"""Render a real `disclose scan` of the samples as docs/scan.svg (used in the README).

    python docs/make_screenshot.py
"""
from __future__ import annotations

import io
import os
import sys
from contextlib import redirect_stdout
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)
from disclose.cli import main  # noqa: E402

COLOURS = {"✔": "#3fb950", "•": "#58a6ff", "?": "#8b949e", "✘": "#f85149", "!": "#d29922"}

buf = io.StringIO()
with redirect_stdout(buf):
    main(["scan", "examples/images"])
lines = ["$ disclose scan examples/images", *buf.getvalue().rstrip().splitlines()]

char_w, line_h, pad = 8.4, 20, 20
width = int(max(map(len, lines)) * char_w + pad * 2)
height = len(lines) * line_h + pad * 2 + 28


def row(i: int, line: str) -> str:
    y = pad + 28 + (i + 1) * line_h - 5
    stripped = line.lstrip()
    colour = COLOURS.get(stripped[:1], "#c9d1d9")
    if i == 0:
        colour = "#7ee787"
    elif "need attention" in line:
        colour = "#f85149"
    if colour != "#c9d1d9" and stripped[:1] in COLOURS:     # colour only the verdict
        verdict, rest = escape(line[:21]), escape(line[21:])
        rest = rest.replace("◀ fails", '<tspan fill="#f85149">◀ fails</tspan>')
        return f'<text x="{pad}" y="{y}" xml:space="preserve"><tspan fill="{colour}">{verdict}</tspan>{rest}</text>'
    return f'<text x="{pad}" y="{y}" fill="{colour}" xml:space="preserve">{escape(line)}</text>'


svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
<rect width="100%" height="100%" rx="10" fill="#0d1117"/>
<circle cx="22" cy="20" r="6" fill="#f85149"/><circle cx="42" cy="20" r="6" fill="#d29922"/><circle cx="62" cy="20" r="6" fill="#3fb950"/>
<g font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace" font-size="14" fill="#c9d1d9">
{chr(10).join(row(i, l) for i, l in enumerate(lines))}
</g>
</svg>
"""
(ROOT / "docs" / "scan.svg").write_text(svg, encoding="utf-8")
print("wrote docs/scan.svg")
