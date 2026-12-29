"""Show a plan: as text for the terminal, and as one printable HTML page."""

import math
from collections import namedtuple
from html import escape

from .advice import timetable, why_left
from .town import clock

# Everything a report needs. `asks` is [(cars, vans, latest start in minutes)].
Result = namedtuple("Result", "town plan slack asks title")


# --- words shared by both reports ------------------------------------------

def count(n, one, many=None):
    return f"{n} {one if n == 1 else many or one + 's'}"


def party(home):
    parts = []
    if home.seats:
        parts.append(count(home.seats, "seat"))
    if home.wheelchairs:
        parts.append(count(home.wheelchairs, "wheelchair"))
    return " + ".join(parts)


def headline(result):
    town, plan = result.town, result.plan
    everyone = sum(h.people for h in town.homes)
    left = sum(town.homes[h].people for h in plan.left)
    ends = [timetable(town, v, r)[-1].leave for v, r in enumerate(plan.routes) if r]
    if not ends:
        return f"0 of {everyone} people out"
    last = clock(town.now, max(ends))
    if left:
        return f"{everyone - left} of {everyone} people out by {last}. {left} left behind."
    return f"All {everyone} people out by {last}"


def fairness_words(result):
    """Say so when wheelchair users are left behind at a higher rate than others."""
    homes = result.town.homes
    left = [homes[h] for h in result.plan.left]
    chairs, chairs_left = sum(h.wheelchairs for h in homes), sum(h.wheelchairs for h in left)
    others, others_left = sum(h.seats for h in homes), sum(h.seats for h in left)
    if chairs_left * others <= others_left * chairs:
        return ""
    return (f"{chairs_left} of {count(chairs, 'wheelchair user')} left behind, "
            f"against {others_left} of {count(others, 'other person', 'other people')}. "
            "The plan saves the most people it can, and that can cost those who are slower "
            "to move. To put a home ahead, set its 'first' column to yes.")


def where(town, home):
    lat, lon = town.points[home.place]
    return home.address or f"{lat:.5f}, {lon:.5f}"


def margin_words(result):
    if result.slack is None:
        return ""
    factor, v = result.slack
    name = result.town.vehicles[v].name
    if math.isinf(factor):
        return "No driving time to lose."
    extra = math.floor((factor - 1) * 100 + 1e-9)
    if extra < 1:
        return f"No margin: any delay on the road makes {name} miss the deadline."
    return f"Holds if driving takes up to {extra}% longer. {name} is the tightest."


def ask_words(result):
    if not result.plan.left:
        return []
    lines = []
    for cars, vans, latest in result.asks:
        need = []
        if cars:
            need.append(count(cars, "more ordinary car") + " (4 seats)")
        if vans:
            need.append(count(vans, "more wheelchair van") + " (3 seats, 2 wheelchair spaces)")
        lines.append(f"{' and '.join(need)}, on the road by {clock(result.town.now, latest)}")
    return lines or ["No mix of up to 3 extra vehicles was enough. Call emergency services."]


# --- terminal --------------------------------------------------------------

def as_text(result):
    town, plan = result.town, result.plan
    out = [f"{result.title}: {clock(town.now, 0)} to {clock(town.now, town.deadline)}", "",
           headline(result)]
    if plan.left:
        out += ["", "NO RIDE. Get these people help now:"]
        for h in plan.left:
            home = town.homes[h]
            first = "  [FIRST]" if home.first else ""
            out.append(f"  {home.name} ({party(home)}): {why_left(town, h)}{first}")
        if fairness_words(result):
            out += ["", "WHO IS LEFT", f"  {fairness_words(result)}"]
        out += ["", "SMALLEST FIX FOUND, any one of:" if result.asks else "SMALLEST FIX"]
        out += [f"  {line}" for line in ask_words(result)]
    if margin_words(result):
        out += ["", "MARGIN", f"  {margin_words(result)}"]
    for v, route in enumerate(plan.routes):
        van = town.vehicles[v]
        out += ["", van.name.upper() + ("" if route else ": not needed, keep on standby")]
        for stop in timetable(town, v, route):
            at = clock(town.now, stop.arrive)
            if stop.kind == "home":
                home = town.homes[stop.index]
                note = f"  [{home.note}]" if home.note else ""
                out.append(f"  {at}  collect {home.name} ({party(home)}), {where(town, home)}{note}")
            else:
                out.append(f"  {at}  drop off at {town.shelters[stop.index].name}")
    return "\n".join(out) + "\n"


# --- drawings --------------------------------------------------------------

def draw_map(town, plan, only=None, width=640, tallest=460):
    """All places. With `only`, one vehicle's route is lit and the rest is grey."""
    pad = 34
    middle = math.radians(sum(p[0] for p in town.points) / len(town.points))
    flat = [(lon * math.cos(middle), -lat) for lat, lon in town.points]
    left, top = min(x for x, _ in flat), min(y for _, y in flat)
    wide = max(x for x, _ in flat) - left or 1e-9
    tall = max(y for _, y in flat) - top or 1e-9
    scale = min((width - 2 * pad) / wide, (tallest - 2 * pad) / tall)
    height = tall * scale + 2 * pad
    shift = (width - wide * scale) / 2
    at = [(round(shift + (x - left) * scale, 1), round(pad + (y - top) * scale, 1))
          for x, y in flat]

    parts = []
    lit = set(range(len(town.homes)))
    if only is not None:
        stops = timetable(town, only, plan.routes[only])
        lit = {s.index for s in stops if s.kind == "home"}
        path = [at[town.vehicles[only].place]]
        path += [at[(town.homes if s.kind == "home" else town.shelters)[s.index].place]
                 for s in stops]
        parts.append(f'<polyline class="route" points="{" ".join(f"{x},{y}" for x, y in path)}"/>')
    for v, van in enumerate(town.vehicles):
        if only in (None, v):
            x, y = at[van.place]
            parts.append(f'<circle class="start" cx="{x}" cy="{y}" r="5">'
                         f'<title>{escape(van.name)} starts here</title></circle>')
    for h, home in enumerate(town.homes):
        x, y = at[home.place]
        look = "dim" if h not in lit else "left" if h in plan.left else "home"
        shape = (f'<rect x="{x - 10}" y="{y - 10}" width="20" height="20" rx="2"/>'
                 if look == "left" else f'<circle cx="{x}" cy="{y}" r="9"/>')
        if h in lit:  # a driver's page must not name anyone else's passengers
            shape += (f'<text x="{x}" y="{y + 3.5}">{h + 1}</text>'
                      f'<title>{h + 1}. {escape(home.name)}: {party(home)}</title>')
        parts.append(f'<g class="{look}">{shape}</g>')
    for shelter in town.shelters:
        x, y = at[shelter.place]
        side, anchor = (-14, "end") if x > width * 0.7 else (14, "start")
        parts.append(f'<g class="shelter"><path d="M{x - 11},{y + 9}v-11l11,-9l11,9v11z"/>'
                     f'<text x="{x + side}" y="{y + 5}" text-anchor="{anchor}">'
                     f'{escape(shelter.name)}</text></g>')
    return (f'<svg viewBox="0 0 {width} {height:.0f}" role="img" '
            f'aria-label="Map of homes and shelters">{"".join(parts)}</svg>')


def draw_timeline(town, plan, width=960):
    """One row per vehicle, one bar per trip, and the deadline."""
    label, right, row = 150, 24, 34
    height = 34 + row * len(town.vehicles)

    def x(minutes):
        return label + minutes / town.deadline * (width - label - right)

    step = next(s for s in (10, 15, 30, 60, 120, 240) if town.deadline / s <= 8)
    parts = []
    tick = -town.now % step
    while tick < town.deadline:
        if x(town.deadline) - x(tick) > 100:  # leave room for the deadline's own label
            parts.append(f'<path class="grid" d="M{x(tick):.1f},24V{height}"/>'
                         f'<text class="tick" x="{x(tick):.1f}" y="15">{clock(town.now, tick)}</text>')
        tick += step
    for v, van in enumerate(town.vehicles):
        y = 32 + row * v
        name = van.name if len(van.name) <= 20 else van.name[:19] + "…"
        parts.append(f'<text class="name" x="0" y="{y + 15}">{escape(name)}</text>')
        if not plan.routes[v]:
            parts.append(f'<text class="name" x="{x(0):.1f}" y="{y + 15}">standby</text>')
        trips, start = {}, van.ready
        for stop in timetable(town, v, plan.routes[v]):
            trips.setdefault(stop.trip, []).append(stop)
        for stops in trips.values():
            end = stops[-1].leave
            riders = sum(town.homes[s.index].people for s in stops if s.kind == "home")
            names = ", ".join(town.homes[s.index].name for s in stops if s.kind == "home")
            size = max(x(end) - x(start) - 2, 1)
            parts.append(f'<g class="trip"><rect x="{x(start):.1f}" y="{y}" width="{size:.1f}" '
                         f'height="22" rx="4"/><title>{clock(town.now, start)} to '
                         f'{clock(town.now, end)}: {escape(names)}</title>')
            if size > 22:
                parts.append(f'<text x="{x(start) + size / 2:.1f}" y="{y + 15}">{riders}</text>')
            parts.append("</g>")
            start = end
    end = x(town.deadline)
    parts.append(f'<path class="deadline" d="M{end:.1f},24V{height}"/><text class="tick" '
                 f'x="{end + right}" y="15" style="text-anchor:end">deadline '
                 f'{clock(town.now, town.deadline)}</text>')
    return (f'<svg viewBox="0 0 {width} {height}" role="img" '
            f'aria-label="Trips by vehicle over time">{"".join(parts)}</svg>')


# --- web page --------------------------------------------------------------

STYLE = """
:root{color-scheme:light dark;--page:#f9f9f9;--card:#fff;--ink:#191919;--soft:#666;--line:#e7e7e7;
--axis:#c2c2c2;--blue:#257de0;--red:#dc3c3d}
@media(prefers-color-scheme:dark){:root{--page:#0b0b0b;--card:#191919;--ink:#efefef;--soft:#9c9c9c;
--line:#303030;--axis:#474747;--blue:#338ced}}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
main{max-width:1040px;margin:auto;padding:32px 20px}
h1{font-size:34px;line-height:1.2;margin:4px 0 8px}h2{font-size:18px;margin:0 0 12px}
p{margin:0 0 8px}.soft{color:var(--soft)}
section{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px 24px;margin-top:16px}
.alert{border:2px solid var(--red)}.alert p{margin-bottom:16px;max-width:75ch}.alert ul{margin:0 0 12px;padding-left:20px}
.two{display:grid;grid-template-columns:3fr 2fr;gap:24px;align-items:start}.two>*{min-width:0}
.scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%}td,th{padding:7px 12px 7px 0;border-top:1px solid var(--line);
text-align:left;vertical-align:top}th{border:0;color:var(--soft);font-weight:400}
td:first-child{font-variant-numeric:tabular-nums;font-weight:600}.who{white-space:nowrap}tr.drop td{color:var(--soft)}
svg{display:block;width:100%;height:auto;font:12px system-ui,sans-serif}svg text{fill:var(--ink)}
.home circle{fill:var(--blue)}.left rect{fill:var(--red)}.dim circle{fill:var(--axis)}
.home circle,.left rect,.dim circle{stroke:var(--card);stroke-width:2}
.home text,.left text{fill:#fff;text-anchor:middle;font-size:10px;font-weight:600}
.shelter path{fill:var(--ink);stroke:var(--card);stroke-width:2}
.shelter text{font-weight:600;font-size:13px;paint-order:stroke;stroke:var(--card);stroke-width:4px}
.start{fill:var(--card);stroke:var(--soft);stroke-width:2}
.route{fill:none;stroke:var(--blue);stroke-width:2;stroke-linejoin:round}
.trip rect{fill:var(--blue)}.trip text{fill:#fff;text-anchor:middle;font-weight:600}
.grid{stroke:var(--line)}.deadline{stroke:var(--soft);stroke-width:1.5;stroke-dasharray:6 4}
.tick{fill:var(--soft);text-anchor:middle}
@media(max-width:720px){.two{grid-template-columns:1fr}.scroll svg{min-width:640px}}
@media print{:root{color-scheme:light;--page:#fff;--card:#fff;--ink:#000;--soft:#444;--line:#ccc;--axis:#bbb;--blue:#257de0}
*{print-color-adjust:exact;-webkit-print-color-adjust:exact}main{max-width:none;padding:0}
section{border:0;padding:8px 0}.alert{border:2px solid var(--red);padding:16px}.sheet{break-before:page}}
"""


def driver_sheet(result, v):
    town, plan = result.town, result.plan
    van, rows = town.vehicles[v], []
    for stop in timetable(town, v, plan.routes[v]):
        at = clock(town.now, stop.arrive)
        if stop.kind == "home":
            home = town.homes[stop.index]
            rows.append(f"<tr><td>{at}</td><td>{stop.index + 1}. {escape(home.name)}<br>"
                        f'<span class="soft">{escape(where(town, home))}</span></td>'
                        f"<td class='who'>{party(home).replace(' + ', '<br>')}</td><td>{escape(home.note)}</td></tr>")
        else:
            rows.append(f'<tr class="drop"><td>{at}</td><td colspan="3">Drop everyone at '
                        f"{escape(town.shelters[stop.index].name)}</td></tr>")
    note = f'<p class="soft">{escape(van.note)}</p>' if van.note else ""
    return (f'<section class="sheet"><h2>{escape(van.name)}</h2>{note}<div class="two">'
            f'<div class="scroll"><table><tr><th>Arrive</th><th>Where</th><th>Who</th><th>Note</th></tr>'
            f'{"".join(rows)}</table></div>{draw_map(town, plan, only=v, width=420, tallest=380)}'
            f"</div></section>")


def as_html(result):
    town, plan = result.town, result.plan
    alert = ""
    if plan.left:
        people = "".join(f"<li><strong>{h + 1}. {escape(town.homes[h].name)}</strong> "
                         f"({party(town.homes[h])}): {escape(why_left(town, h))}</li>"
                         for h in plan.left)
        asks = "".join(f"<li>{escape(line)}</li>" for line in ask_words(result))
        title = "Smallest fix found, any one of" if result.asks else "Smallest fix"
        alert = (f'<section class="alert"><h2>⚠ No ride: get these people help now</h2>'
                 f"<ul>{people}</ul><p>{escape(fairness_words(result))}</p><h2>{title}</h2><ul>{asks}</ul></section>")
    standby = [escape(van.name) for v, van in enumerate(town.vehicles) if not plan.routes[v]]
    spare = f'<p class="soft">On standby: {", ".join(standby)}</p>' if standby else ""
    unreached = ", a red square has no ride" if plan.left else ""
    sheets = "".join(driver_sheet(result, v) for v, route in enumerate(plan.routes) if route)
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(result.title)}: evacuation rides</title><style>{STYLE}</style></head><body><main>
<p class="soft">{escape(result.title)} · {clock(town.now, 0)} to {clock(town.now, town.deadline)}</p>
<h1>{escape(headline(result))}</h1><p>{escape(margin_words(result))}</p>
{alert}
<section><h2>Trips, with people on board</h2><div class="scroll">{draw_timeline(town, plan)}</div>{spare}</section>
<section><h2>Map</h2><p class="soft">A blue dot has a ride{unreached}, a small ring is where a driver starts.
Numbers match the driver sheets.</p>{draw_map(town, plan, width=960, tallest=460)}</section>
{sheets}
</main></body></html>
"""
