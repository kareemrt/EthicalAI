"""Hand-rolled SVG charts. No matplotlib, no JS - just strings that render anywhere."""

from __future__ import annotations

from html import escape

from .audit import Dimension

COLORS = {"ok": "#2a9d8f", "warn": "#e9a23b", "fail": "#d1495b"}
INK, MUTED, GRID, CARD = "#1f2933", "#6b7785", "#d9dee4", "#ffffff"


def impact_chart(dim: Dimension, threshold: float = 0.8, width: int = 720) -> str:
    """Horizontal bar chart of impact ratios with the four-fifths line marked."""
    row, top, label_w, value_w = 30, 70, 210, 150
    plot_w = width - label_w - value_w - 24
    height = top + row * len(dim.groups) + 34
    scale = 1.0  # impact ratio is capped at 1.0 (reference group) on the axis

    def x(v: float) -> float:
        return label_w + plot_w * min(v, scale) / scale

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif" '
        f'role="img" aria-label="Impact ratios by {escape(dim.name)}">',
        f'<rect width="{width}" height="{height}" rx="12" fill="{CARD}" stroke="{GRID}"/>',
        f'<text x="20" y="28" font-size="15" font-weight="600" fill="{INK}">Impact ratio by {escape(dim.name)}</text>',
        f'<text x="20" y="44" font-size="11" fill="{MUTED}">Selection rate ÷ rate of reference group '
        f'({escape(dim.reference)}). Below {threshold:.2f} fails the four-fifths rule.</text>',
    ]
    for tick in (0, 0.25, 0.5, 0.75, 1.0):
        tx = x(tick)
        out.append(f'<line x1="{tx:.1f}" y1="{top - 4}" x2="{tx:.1f}" y2="{height - 30}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{tx:.1f}" y="{height - 14}" font-size="10" fill="{MUTED}" text-anchor="middle">{tick:.2f}</text>')

    for i, g in enumerate(dim.groups):
        y = top + i * row
        ir = g.impact_ratio or 0.0
        color = COLORS[g.status]
        opacity = "1" if g.trusted else "0.45"
        name = g.name if len(g.name) <= 28 else g.name[:27] + "…"
        out.append(f'<text x="{label_w - 10}" y="{y + 18}" font-size="12" fill="{INK}" text-anchor="end">{escape(name)}</text>')
        out.append(f'<rect x="{label_w}" y="{y + 6}" width="{max(x(ir) - label_w, 2):.1f}" height="17" rx="4" fill="{color}" fill-opacity="{opacity}"/>')
        tag = "" if g.trusted else (" · small n" if g.small else " · unknown")
        out.append(
            f'<text x="{label_w + plot_w + 10}" y="{y + 18}" font-size="12" fill="{INK}">'
            f'<tspan font-weight="600">{ir:.3f}</tspan><tspan fill="{MUTED}">  {g.rate:.1%}{tag}</tspan></text>'
        )

    tx = x(threshold)
    out.append(f'<line x1="{tx:.1f}" y1="{top - 8}" x2="{tx:.1f}" y2="{height - 30}" stroke="{COLORS["fail"]}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    out.append(f'<text x="{tx + 4:.1f}" y="{top - 10}" font-size="10" fill="{COLORS["fail"]}">4/5 rule</text>')
    out.append("</svg>")
    return "\n".join(out)
