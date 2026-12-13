"""Tiny inline-SVG bar chart of impact ratios. No plotting library needed."""

from __future__ import annotations

from html import escape

from .metrics import FOUR_FIFTHS, AttributeAudit

COLORS = {
    "reference": "#2f6f4f",
    "ok": "#3f9e6e",
    "review": "#d59a1c",
    "adverse": "#c8423b",
}


def impact_chart(audit: AttributeAudit, width: int = 640) -> str:
    groups = [g for g in audit.groups if g.impact_ratio is not None]
    groups.sort(key=lambda g: -g.impact_ratio)
    label_w, row_h, pad = 170, 30, 24
    plot_w = width - label_w - 70
    height = pad * 2 + row_h * len(groups)
    x = lambda r: label_w + plot_w * min(r, 1.2) / 1.2  # noqa: E731

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="Impact ratios by {escape(audit.attribute)}" '
        f'font-family="system-ui, sans-serif" font-size="13">'
    ]
    t = x(FOUR_FIFTHS)  # threshold line drawn first so bars sit on top of it
    out.append(
        f'<line x1="{t:.1f}" x2="{t:.1f}" y1="{pad - 8}" y2="{height - pad + 8}" '
        f'stroke="currentColor" stroke-dasharray="4 3" opacity=".6"/>'
        f'<text x="{t:.1f}" y="{pad - 12}" text-anchor="middle" fill="currentColor" '
        f'font-size="11">4/5ths = 0.80</text>'
    )
    for i, g in enumerate(groups):
        y = pad + i * row_h
        out.append(
            f'<text x="{label_w - 10}" y="{y + 19}" text-anchor="end" fill="currentColor">'
            f"{escape(g.group)}</text>"
            f'<rect x="{label_w}" y="{y + 5}" width="{x(g.impact_ratio) - label_w:.1f}" '
            f'height="{row_h - 10}" rx="3" fill="{COLORS[g.status]}"/>'
            f'<text x="{x(g.impact_ratio) + 6:.1f}" y="{y + 19}" fill="currentColor">'
            f"{g.impact_ratio:.2f}</text>"
        )
    out.append("</svg>")
    return "".join(out)
