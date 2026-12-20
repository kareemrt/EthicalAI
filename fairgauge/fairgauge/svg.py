"""Render impact ratios as a self-contained SVG bar chart (light + dark aware)."""

from __future__ import annotations

from html import escape

from .metrics import ADVERSE, EXCLUDED, REFERENCE, WATCH, Audit

W, LABEL_W, ROW, HEAD, PAD = 760, 230, 24, 30, 16
BAR_W = W - LABEL_W - 70

STYLE = """
text{font:12px -apple-system,Segoe UI,Helvetica,Arial,sans-serif;fill:#1f2328}
.h{font-weight:600;font-size:13px}.m{fill:#59636e}.grid{stroke:#d1d9e0}
.thr{stroke:#cf222e;stroke-dasharray:4 3}.track{fill:#eef1f4}
.ok{fill:#2f81f7}.reference{fill:#1a7f37}.watch{fill:#d29922}.adverse{fill:#cf222e}.excluded{fill:#afb8c1}
@media (prefers-color-scheme:dark){text{fill:#e6edf3}.m{fill:#9198a1}.grid{stroke:#3d444d}
.track{fill:#262c36}.thr{stroke:#f85149}.adverse{fill:#f85149}}
"""


def chart(audit: Audit, title: str = "Impact ratio by group") -> str:
    rows = sum(len(d.groups) for d in audit.dimensions)
    top = 44
    height = top + len(audit.dimensions) * HEAD + rows * ROW + 46
    x0 = LABEL_W
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" '
           f'width="{W}" height="{height}" role="img" aria-label="{escape(title)}">',
           f"<style>{STYLE}</style>",
           f'<text class="h" x="{PAD}" y="22">{escape(title)}</text>',
           f'<text class="m" x="{W - PAD}" y="22" text-anchor="end">'
           f'dashed line = {audit.threshold:.2f} four-fifths threshold</text>']

    y = top
    for dim in audit.dimensions:
        out.append(f'<text class="h" x="{PAD}" y="{y + 19}">{escape(dim.name)}</text>')
        y += HEAD
        for g in dim.groups:
            ratio = g.impact_ratio or 0.0
            w = max(1.0, BAR_W * min(ratio, 1.0))
            out.append(f'<text x="{x0 - 10}" y="{y + 15}" text-anchor="end">{escape(g.name)}</text>')
            out.append(f'<rect class="track" x="{x0}" y="{y + 4}" width="{BAR_W}" height="{ROW - 8}" rx="3"/>')
            out.append(f'<rect class="{g.status}" x="{x0}" y="{y + 4}" width="{w:.1f}" height="{ROW - 8}" rx="3">'
                       f"<title>{escape(g.name)}: rate {g.rate:.1%}, ratio {ratio:.2f} ({g.status})</title></rect>")
            tag = {ADVERSE: " ▲", WATCH: " △", REFERENCE: " ref", EXCLUDED: " n/a"}.get(g.status, "")
            out.append(f'<text class="m" x="{x0 + BAR_W + 8}" y="{y + 15}">{ratio:.2f}{tag}</text>')
            y += ROW

    tx = x0 + BAR_W * audit.threshold
    out.append(f'<line class="thr" x1="{tx:.1f}" x2="{tx:.1f}" y1="{top}" y2="{y}"/>')
    for t in (0, 0.25, 0.5, 0.75, 1.0):
        gx = x0 + BAR_W * t
        out.append(f'<line class="grid" x1="{gx:.1f}" x2="{gx:.1f}" y1="{y}" y2="{y + 5}"/>')
        out.append(f'<text class="m" x="{gx:.1f}" y="{y + 18}" text-anchor="middle">{t:g}</text>')

    lx, ly = PAD, height - 10
    for cls, name in (("reference", "reference"), ("ok", "ok"), ("watch", "watch"),
                      ("adverse", "adverse impact"), ("excluded", "too small")):
        out.append(f'<rect class="{cls}" x="{lx}" y="{ly - 9}" width="10" height="10" rx="2"/>'
                   f'<text class="m" x="{lx + 15}" y="{ly}">{name}</text>')
        lx += 30 + 7 * len(name)
    out.append("</svg>")
    return "\n".join(out)
