"""Turn results into a terminal summary, a CSV and a one-file HTML report."""

import csv
import math
from html import escape

from .compare import STATUSES

LABELS = {"lost": "Lost", "slower": "Slower", "gained": "Gained",
          "kept": "Kept", "never": "Never had it"}
SHAPES = {  # shape as well as colour, so the map survives greyscale and colour blindness
    "never": '<circle r="3"/>', "kept": '<circle r="3.5"/>',
    "gained": '<rect x="-4.5" y="-4.5" width="9" height="9" rx="1"/>',
    "slower": '<path d="M0-6 5.5 4.5h-11z"/>', "lost": '<path d="M0-7 7 0 0 7-7 0z"/>'}


def clock(t):
    day, t = divmod(round(t), 86400)
    return f"{t // 3600:02d}:{t % 3600 // 60:02d}" + {0: "", 1: " next day", -1: " day before"}[day]


def number(n):
    return f"{n:,.0f}"


def by_place(rows):
    """[(place, its rows, {status: people})]"""
    groups = {}
    for r in rows:
        groups.setdefault(r.place, []).append(r)
    return [(place, group, {s: sum(r.home.people for r in group if r.status == s)
                            for s in STATUSES}) for place, group in groups.items()]


def was(row):
    """The round trip that used to work, in clock times."""
    return (f"left {clock(row.place.arrive_by - row.out_before * 60)}, "
            f"home {clock(row.place.leave_after + row.back_before * 60)}")


def worst(group):
    return sorted((r for r in group if r.status == "lost"),
                  key=lambda r: (-r.home.people, r.home.name))


def fix_line(fix, total):
    calls = fix.trip.calls
    return (f"Route {fix.trip.route} {clock(calls[0].dep)}"
            + (f" to {fix.trip.headsign}" if fix.trip.headsign else ""),
            f"{number(fix.reconnected)} of {number(total)} lost round trips won back")


def text(rows, fixes, unit, show=5):
    lines = []
    for place, group, count in by_place(rows):
        had = count["lost"] + count["slower"] + count["kept"]
        lines += [f"{place.name}  (there by {clock(place.arrive_by)}, "
                  f"leave {clock(place.leave_after)})",
                  f"  {number(had)} {unit} could make the round trip; "
                  f"{number(count['lost'])} no longer can"
                  + (f" ({count['lost'] / had:.0%})" if had else "")
                  + f". Slower: {number(count['slower'])}. Gained: {number(count['gained'])}."]
        losers = worst(group)
        lines += [f"    - {r.home.name}: {r.reason} (was: {was(r)})" for r in losers[:show]]
        if len(losers) > show:
            lines.append(f"    ... and {len(losers) - show} more")
        lines.append("")
    if fixes:
        total = sum(r.home.people for r in rows if r.status == "lost")
        lines.append("Withdrawn trips worth restoring first (running total)")
        for i, fix in enumerate(fixes, 1):
            trip, effect = fix_line(fix, total)
            lines.append(f"  {i}. {trip}: {effect}")
        lines.append("")
    return "\n".join(lines)


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        out = csv.writer(f)
        out.writerow("home lat lon people place status reason "
                     "out_before back_before out_after back_after".split())
        for r in rows:
            out.writerow([r.home.name, *r.home.point, r.home.people, r.place.name, r.status,
                          r.reason, r.out_before, r.back_before, r.out_after, r.back_after])


def svg_map(place, group, size=460, pad=18):
    """Homes as marks, drawn in status order so losses sit on top."""
    points = [r.home.point for r in group] + [place.point]
    south, north = min(p[0] for p in points), max(p[0] for p in points)
    west, east = min(p[1] for p in points), max(p[1] for p in points)
    squash = math.cos(math.radians((south + north) / 2))
    scale = (size - 2 * pad) / max(north - south, (east - west) * squash, 1e-9)
    height = (north - south) * scale + 2 * pad
    width = (east - west) * squash * scale + 2 * pad

    def at(p):
        return f"{pad + (p[1] - west) * squash * scale:.1f} {pad + (north - p[0]) * scale:.1f}"

    marks = []
    for r in sorted(group, key=lambda r: -STATUSES.index(r.status)):
        note = f"{r.home.name}: {r.reason or LABELS[r.status].lower()}"
        if r.status == "lost":
            note += f" (was: {was(r)})"
        marks.append(f'<g class="{r.status}" transform="translate({at(r.home.point)})">'
                     f"<title>{escape(note)}</title>{SHAPES[r.status]}</g>")
    x, y = at(place.point).split()
    anchor, dx = ("end", -13) if float(x) > width / 2 else ("start", 13)
    return (f'<svg viewBox="0 0 {width:.0f} {height:.0f}" role="img" '
            f'aria-label="Map of homes and their access to {escape(place.name)}">'
            + "".join(marks) +
            f'<g class="place" transform="translate({x} {y})"><circle r="8"/>'
            f'<circle r="3"/><text x="{dx}" y="4" text-anchor="{anchor}">{escape(place.name)}'
            "</text></g></svg>")


STYLE = """
:root{color-scheme:light dark;--bg:#fff;--ink:#191919;--soft:#666;--line:#e4e4e4;
--lost:#f47230;--slower:#00b894;--gained:#257de0;--kept:#a9a9a9}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--soft:#9c9c9c;
--line:#383838;--lost:#e76624;--slower:#00a888;--gained:#338ced;--kept:#777}}
body{background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif;
max-width:1040px;margin:0 auto;padding:32px 20px}
h1{font-size:28px;line-height:1.2;margin:0 0 4px}h2{font-size:18px;margin:0}
p{margin:4px 0}.soft,th{color:var(--soft)}
section{border-top:1px solid var(--line);padding:24px 0;margin-top:24px}
.split{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,400px),1fr));gap:28px}
.key{display:flex;flex-wrap:wrap;gap:6px 18px;margin-top:16px}
.key span{display:flex;align-items:center;gap:6px}
svg{width:100%;height:auto;max-height:460px}.key svg{width:16px;height:16px}
g{stroke:var(--bg);stroke-width:1.5}
.lost{fill:var(--lost)}.slower{fill:var(--slower)}.gained{fill:var(--gained)}
.kept{fill:var(--kept)}.never{fill:var(--bg);stroke:var(--kept)}
.place{fill:var(--ink)}.place circle+circle{fill:var(--bg);stroke:none}
.place text{font-size:13px;font-weight:600;stroke-width:4;paint-order:stroke}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13.5px}
th,td{text-align:left;padding:6px 12px 6px 0;border-bottom:1px solid var(--line);
vertical-align:top}th{font-weight:500}
"""


def html(rows, fixes, unit, title, show=12):
    groups = by_place(rows)
    lost = sum(count["lost"] for _, _, count in groups)
    key = "".join(f'<span><svg viewBox="-8 -8 16 16" aria-hidden="true"><g class="{s}">{SHAPES[s]}'
                  f"</g></svg>{LABELS[s]}</span>" for s in STATUSES)
    parts = [f'<!DOCTYPE html><html lang="en"><meta charset="utf-8"><title>{escape(title)}</title>'
             '<meta name="viewport" content="width=device-width,initial-scale=1">'
             f"<style>{STYLE}</style><h1>{escape(title)}</h1>"
             f'<p class="soft">{number(lost)} round trips lost across {len(groups)} places, '
             f'counted in {unit}. Hover or tap a mark for details.</p><div class="key">{key}</div>']
    if fixes:
        items = "".join("<li><strong>{}</strong>: {}</li>".format(
            *map(escape, fix_line(f, lost))) for f in fixes)
        parts.append(f"<section><h2>Restore these trips first</h2><p class=soft>Each line "
                     f"includes the ones above it.</p><ol>{items}</ol></section>")
    for place, group, count in groups:
        had = count["lost"] + count["slower"] + count["kept"]
        losers = worst(group)
        table = "".join(f"<tr><td>{escape(r.home.name)}<td>{r.reason}<td>{was(r)}</tr>"
                        for r in losers[:show])
        more = f"<p class=soft>and {len(losers) - show} more</p>" if len(losers) > show else ""
        parts.append(
            f'<section class="split"><div>{svg_map(place, group)}</div><div>'
            f"<h2>{escape(place.name)}</h2><p class=soft>There by {clock(place.arrive_by)}, "
            f"leave {clock(place.leave_after)}</p><p><strong>{number(count['lost'])} of "
            f"{number(had)}</strong> {unit} lose the round trip. {number(count['slower'])} slower, "
            f"{number(count['gained'])} gained.</p>"
            + (f'<div class="scroll"><table><tr><th>From<th>Now<th>Used to work</tr>{table}'
               f"</table></div>{more}" if losers else "") + "</div></section>")
    return "\n".join(parts) + "</html>\n"
