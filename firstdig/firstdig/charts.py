"""Two dependency-free SVG charts: the gains curve and the city map."""

import math
from collections import defaultdict

BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
RAMP = ("#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e")
STEPS = (0.05, 0.1, 0.15, 0.2, 0.3, 0.4)  # upper edge of every ramp colour but the last


def gains_chart(gains, title):
    """Share of bad pipes found against share of digs made."""
    left, top, width, height = 56, 84, 470, 300
    x = lambda i: left + width * i / (len(gains["model"]) - 1)
    y = lambda v: top + height * (1 - v)
    out = [_text(left, 28, title, 16, INK, weight=600)]
    out.append(_text(left, 48, "Share of lead and galvanized lines found, by share of digs made", 12))

    for tick in range(0, 101, 25):
        at = y(tick / 100)
        out.append(f'<path d="M{left} {at}H{left + width}" stroke="{GRID}"/>')
        out.append(_text(left - 8, at + 4, f"{tick}%", 11, anchor="end"))
        out.append(_text(left + width * tick / 100, top + height + 20, f"{tick}%", 11, anchor="middle"))
    out.append(_text(left + width / 2, top + height + 40, "digs made", 12, anchor="middle"))
    out.append(f'<path d="M{left} {y(0)}L{left + width} {y(1)}" stroke="{MUTED}" '
               'stroke-width="1.5" stroke-dasharray="6 4"/>')

    series = (("oldest", ORANGE, "oldest pipe first"), ("model", BLUE, "firstdig"))
    for key, colour, name in series:
        points = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(gains[key]))
        out.append(f'<polyline points="{points}" fill="none" stroke="{colour}" stroke-width="2" '
                   'stroke-linejoin="round" stroke-linecap="round"/>')
        for i, v in enumerate(gains[key]):
            tip = f"{name}: {i / (len(gains[key]) - 1):.0%} of digs finds {v:.0%}"
            out.append(f'<circle cx="{x(i):.1f}" cy="{y(v):.1f}" r="10" fill="transparent">'
                       f"<title>{tip}</title></circle>")

    legend = ((BLUE, "", "firstdig"), (ORANGE, "", "oldest pipe first"), (MUTED, "6 4", "no ranking"))
    for i, (colour, dash, name) in enumerate(legend):
        at = left + i * 140
        out.append(f'<path d="M{at} 66h20" stroke="{colour}" stroke-width="2" stroke-dasharray="{dash}"/>')
        out.append(_text(at + 26, 70, name, 12, INK))
    return _svg(560, 440, title, out)


def city_map(scored, title, size=400, width=640):
    """Average estimate per map square. Squares, not homes: no address is singled out."""
    placed = [d for d in scored if d.line.lat is not None]
    if not placed:
        return ""
    shrink = math.cos(math.radians(sum(d.line.lat for d in placed) / len(placed)))
    cells = defaultdict(list)
    for d in placed:
        cells[int(d.line.lon * 111_320 * shrink // size), int(d.line.lat * 111_320 // size)].append(d.chance)

    west, south = min(c[0] for c in cells), min(c[1] for c in cells)
    columns, rows = max(c[0] for c in cells) - west + 1, max(c[1] for c in cells) - south + 1
    pitch, top = min((width - 32) / columns, 24), 100
    out = [_text(16, 28, title, 16, INK, weight=600)]
    out.append(_text(16, 48, f"Average estimate per {size} m square, unknown lines only", 12))
    for i, colour in enumerate(RAMP):
        out.append(f'<rect x="{16 + i * 44}" y="60" width="42" height="10" fill="{colour}"/>')
        if i:
            out.append(_text(15 + i * 44, 84, f"{STEPS[i - 1]:.0%}", 11, anchor="middle"))
    for (cx, cy), chances in sorted(cells.items()):
        mean = sum(chances) / len(chances)
        colour = RAMP[sum(mean >= s for s in STEPS)]
        out.append(f'<rect x="{16 + (cx - west) * pitch:.1f}" y="{top + (south + rows - 1 - cy) * pitch:.1f}" '
                   f'width="{pitch - 1:.1f}" height="{pitch - 1:.1f}" rx="1.5" fill="{colour}">'
                   f"<title>{len(chances)} unknown lines, average {mean:.0%}</title></rect>")
    return _svg(width, round(top + rows * pitch + 16), title, out)


def _text(x, y, words, size, fill=MUTED, anchor="start", weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
            f'text-anchor="{anchor}" font-weight="{weight}">{words}</text>')


def _svg(width, height, label, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'role="img" aria-label="{label}" font-family="system-ui, sans-serif">\n'
            f'<rect width="{width}" height="{height}" rx="8" fill="#ffffff"/>\n' + "\n".join(parts) + "\n</svg>\n")
