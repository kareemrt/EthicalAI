"""Turn a plan into a summary, plain text, two SVG charts and a one-file HTML page."""

import math
from html import escape

STYLE = """
.cr{--bg:#fff;--ink:#191919;--soft:#666;--line:#e4e4e4;--out:#c4c4c4;--had:#257de0;--new:#f47230}
@media(prefers-color-scheme:dark){.cr{--bg:#191919;--ink:#efefef;--soft:#9c9c9c;--line:#383838;--out:#555;--had:#338ced;--new:#e76624}}
.cr text{font:13px system-ui,sans-serif;fill:var(--ink)}.cr .soft{fill:var(--soft)}.cr .num{text-anchor:end}
.cr .bg{fill:var(--bg)}.cr .out{fill:var(--out)}.cr .had{fill:var(--had)}.cr .new{fill:var(--new)}.cr .line{stroke:var(--line)}
.cr .open{fill:var(--bg);stroke:var(--ink);stroke-width:2}.cr .pick{fill:var(--ink);stroke:var(--bg);stroke-width:2}
.cr .tag{fill:var(--bg);text-anchor:middle;font-weight:700;font-size:10px}
"""
PAGE_STYLE = """
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif}
main{max-width:820px;margin:auto;padding:32px 20px}h1{font-size:28px;line-height:1.25;margin:0 0 8px}h2{font-size:19px;margin:36px 0 8px}
p{color:var(--soft);margin:0 0 16px}svg{max-width:100%;height:auto}.wide{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:6px 8px;border-bottom:1px solid var(--line);text-align:right;font-variant-numeric:tabular-nums}
td:first-child,th:first-child,.name{text-align:left}
"""


def summarise(areas, sites, plan, goal, walk, detour):
    """Everything the outputs show, as plain JSON-ready data."""
    total = sum(a.people for a in areas)
    groups = {}
    for i, a in enumerate(areas):
        g = groups.setdefault(a.group, {"group": a.group, "people": 0, "before": 0, "after": 0})
        g["people"] += a.people
        g["before"] += a.people * (i in plan.before)
        g["after"] += a.people * (i in plan.after)
    return {
        "goal": goal, "walk_metres": walk, "detour": detour, "people": total,
        "open_sites": sum(s.open for s in sites),
        "reached_before": sum(g["before"] for g in groups.values()),
        "reached_after": sum(g["after"] for g in groups.values()),
        "certainty": round(plan.certainty, 3),
        "new_sites": [{"id": sites[s].id, "name": sites[s].name, "lat": sites[s].lat, "lon": sites[s].lon,
                       "newly_reached": gain} for s, gain in zip(plan.chosen, plan.steps)],
        "groups": sorted((g for g in groups.values() if g["people"]),
                         key=lambda g: (g["after"] / g["people"], -g["people"])),
    }


def headline(s):
    now = f"{_pct(s['reached_before'], s['people'])} of {s['people']:,.0f} people at risk can walk to an open centre"
    if not s["new_sites"]:
        return now + "."
    n = len(s["new_sites"])
    return f"{now}. {n} more site{'s' * (n > 1)} would make it {_pct(s['reached_after'], s['people'])}."


def certainty_line(s):
    return (f"These sites add at least {math.floor(s['certainty'] * 100)}% of what the best possible choice "
            f"could add{' (on the fair score)' * (s['goal'] == 'fair')}.")


def text(s):
    lines = [headline(s), f"Walk: up to {s['walk_metres']:g} m. Goal: {s['goal']}. Open now: {s['open_sites']} sites."]
    if s["new_sites"]:
        lines += ["", "Open next, in this order", *(
            f"{n:>3}. {site['name'][:44]:<44} {site['newly_reached']:>+8,.0f} people"
            for n, site in enumerate(s["new_sites"], 1)), "", certainty_line(s)]
    lines += ["", f"{'Least served first':<26}{'at risk':>9}{'now':>7}{'after':>7}"]
    lines += [f"{g['group'][:25]:<26}{g['people']:>9,.0f}{_pct(g['before'], g['people']):>7}"
              f"{_pct(g['after'], g['people']):>7}" for g in s["groups"]]
    return "\n".join(lines)


def map_svg(areas, sites, plan, width=760):
    """Each dot is an area sized by people at risk. Only open sites near the areas are drawn."""
    pad, top = 16, 64
    lats, lons = [a.lat for a in areas], [a.lon for a in areas]
    south, north, west, east = min(lats), max(lats), min(lons), max(lons)
    squash = math.cos(math.radians((south + north) / 2))  # a degree of longitude shrinks away from the equator
    scale = min((width - 2 * pad) / max((east - west) * squash, 1e-3), 860 / max(north - south, 1e-3))
    left = (width - (east - west) * squash * scale) / 2
    height = top + (north - south) * scale + pad
    most = max(a.people for a in areas) or 1

    def xy(p):
        return left + (p.lon - west) * squash * scale, top + (north - p.lat) * scale

    def state(i):
        return "had" if i in plan.before else "new" if i in plan.after else "out"

    parts = []
    for i in sorted(range(len(areas)), key=lambda i: (state(i) != "out", -areas[i].people)):
        a, (x, y) = areas[i], xy(areas[i])
        parts.append(f'<circle class="{state(i)}" cx="{x:.1f}" cy="{y:.1f}" r="{1.5 + 5.5 * math.sqrt(a.people / most):.1f}">'
                     f'<title>{escape(a.group)}: {a.people:,.0f} people at risk</title></circle>')
    for site in sites:
        if site.open and south <= site.lat <= north and west <= site.lon <= east:
            x, y = xy(site)
            parts.append(f'<rect class="open" x="{x - 3:.1f}" y="{y - 3:.1f}" width="6" height="6">'
                         f'<title>{escape(site.name)} (open)</title></rect>')
    for n, s in enumerate(plan.chosen, 1):
        x, y = xy(sites[s])
        parts.append(f'<g><title>{n}. {escape(sites[s].name)}</title><circle class="pick" cx="{x:.1f}" cy="{y:.1f}" r="7"/>'
                     f'<text class="tag" x="{x:.1f}" y="{y + 3.5:.1f}">{n}</text></g>')
    legend = _legend(pad, 20, ["had", "new", "out"]) + (
        f'<rect class="open" x="{pad + 1}" y="35" width="8" height="8"/><text class="soft" x="{pad + 17}" y="44">Open centre</text>'
        f'<circle class="pick" cx="{pad + 127}" cy="39" r="7"/><text class="soft" x="{pad + 141}" y="44">Proposed centre, numbered by priority</text>')
    return _svg(width, height, "Map of who can walk to a cooling centre", legend + "".join(parts))


def groups_svg(s, width=760):
    """Share of each group within reach, now and after, least served first."""
    row, top, left, right = 26, 60, 180, 56
    span = width - left - right
    peak = max((g["after"] / g["people"] for g in s["groups"]), default=0)
    axis = next(m for m in (.1, .2, .4, .6, .8, 1) if peak <= m + 1e-9)
    height = top + row * len(s["groups"]) + 10
    parts = [_legend(16, 20, ["had", "new"])]
    for tick in range(5):
        x = left + span * tick / 4
        parts.append(f'<line class="line" x1="{x:.1f}" x2="{x:.1f}" y1="{top - 6}" y2="{height - 8}"/>'
                     f'<text class="soft" style="text-anchor:middle" x="{x:.1f}" y="{top - 12}">{axis * tick / 4 * 100:g}%</text>')
    for n, g in enumerate(s["groups"]):
        y = top + n * row
        had, after = (span * g[k] / g["people"] / axis for k in ("before", "after"))
        parts.append(f'<g><title>{escape(g["group"])}: {g["before"]:,.0f} reached now, {g["after"]:,.0f} after, '
                     f'of {g["people"]:,.0f}</title><text class="num" x="{left - 10}" y="{y + 15}">{escape(g["group"][:24])}</text>')
        if had:
            parts.append(f'<rect class="had" x="{left}" y="{y + 3}" width="{had:.1f}" height="16"/>')
        if after - had > .5:
            gap = 2 if had else 0
            parts.append(f'<rect class="new" x="{left + had + gap:.1f}" y="{y + 3}" width="{max(after - had - gap, 1):.1f}" height="16"/>')
        parts.append(f'<text class="soft" x="{left + after + 6:.1f}" y="{y + 15}">{_pct(g["after"], g["people"])}</text></g>')
    return _svg(width, height, "Share of each group within walking distance", "".join(parts))


def html_page(areas, sites, plan, s):
    picks = "".join(f'<tr><td>{n}</td><td class="name">{escape(p["name"])}</td><td>{p["newly_reached"]:,.0f}</td></tr>'
                    for n, p in enumerate(s["new_sites"], 1))
    rows = "".join(f'<tr><td>{escape(g["group"])}</td><td>{g["people"]:,.0f}</td><td>{g["before"]:,.0f}</td>'
                   f'<td>{g["after"]:,.0f}</td><td>{_pct(g["after"], g["people"])}</td></tr>' for g in s["groups"])
    proposal = (f'<h2>Open next, in this order</h2><p>{certainty_line(s)}</p><div class="wide"><table><tr><th>#</th>'
                f'<th class="name">Site</th><th>People newly reached</th></tr>{picks}</table></div>') if picks else ""
    return f"""<!doctype html>
<html lang="en" class="cr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Cooling centre reach</title><style>{STYLE}{PAGE_STYLE}</style></head><body><main>
<h1>{headline(s)}</h1>
<p>Counts a walk of up to {s['walk_metres']:g} m, taking streets as {s['detour']:g} times the straight-line distance.
Goal: {s['goal']}. Distances are estimates: check routes, shade, opening hours and capacity on the ground.</p>
<h2>Who can walk to a centre</h2>{map_svg(areas, sites, plan)}
{proposal}
<h2>Least served first</h2>{groups_svg(s)}
<div class="wide"><table><tr><th>Group</th><th>At risk</th><th>Reached now</th><th>Reached after</th><th>Share after</th></tr>{rows}</table></div>
</main></body></html>
"""


def _legend(x, y, keys):
    names = {"had": "Within reach now", "new": "Newly within reach", "out": "Still out of reach"}
    return "".join(f'<circle class="{k}" cx="{x + 5 + n * 160}" cy="{y - 5}" r="5"/>'
                   f'<text class="soft" x="{x + 17 + n * 160}" y="{y}">{names[k]}</text>' for n, k in enumerate(keys))


def _svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" class="cr" viewBox="0 0 {width} {height:.0f}" width="{width}" '
            f'height="{height:.0f}" role="img" aria-label="{title}"><style>{STYLE}</style>'
            f'<rect class="bg" width="100%" height="100%"/>{body}</svg>\n')


def _pct(part, whole):
    return f"{100 * part / whole:.1f}%"
