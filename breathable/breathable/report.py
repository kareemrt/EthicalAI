"""Turn a plan into words, charts and a one-page printable report."""

from collections import Counter
from html import escape

INK, MUTED, GRID, NOW, PLAN = "#191919", "#666666", "#e4e4e4", "#9c9c9c", "#257de0"
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"


def kit_list(option):
    counts = Counter(option.kits)
    return ", ".join(f"{n} x {kit}" for kit, n in counts.items()) or "-"


def ranked(rooms, picks):
    """Rooms that get something first, then by how smoky they are today."""
    return sorted(zip(rooms, picks), key=lambda rp: (not rp[1].kits, -rp[0].ratio()))


def shopping(picks):
    return Counter(k for o in picks for k in o.kits)


def text(rooms, picks, facts):
    width = max(len(r.name) for r in rooms)
    lines = [facts["headline"], facts["compare"], facts["worst"], "",
             f"{'Room':<{width}}  {'Now':>5} {'Plan':>5}  Put here"]
    for room, o in ranked(rooms, picks):
        lines.append(f"{room.name:<{width}}  {facts['outdoor'] * room.ratio():>5.0f} "
                     f"{facts['outdoor'] * room.ratio(o.cadr):>5.0f}  {kit_list(o)}")
    lines += ["", f"Now and Plan are PM2.5 in ug/m3 when it is {facts['outdoor']:g} outdoors.",
              "To buy: " + (", ".join(f"{n} x {k}" for k, n in shopping(picks).items())
                            or "nothing") + f". Cost {facts['cost']:,}.",
              facts["assume"]]
    return "\n".join(lines)


# ---------- charts ----------

def _svg(width, height, title, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
            f'width="{width}" height="{height}" role="img" font-family="{FONT}" font-size="13">'
            f"<title>{escape(title)}</title>"
            f'<rect width="{width}" height="{height}" fill="#ffffff"/>'
            f'<text x="16" y="28" font-size="16" font-weight="600" fill="{INK}">'
            f"{escape(title)}</text>{''.join(body)}</svg>\n")


def _text(x, y, s, anchor="start", fill=MUTED, weight=400):
    return (f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{fill}" '
            f'font-weight="{weight}">{escape(str(s))}</text>')


def _line(x1, y1, x2, y2, color=GRID, width=1, extra=""):
    return (f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
            f'stroke="{color}" stroke-width="{width}" {extra}/>')


def _dot(x, y, color, tip=""):
    return (f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{color}" stroke="#ffffff" '
            f'stroke-width="2"><title>{escape(tip)}</title></circle>')


def rooms_chart(rooms, picks):
    """One row per room: smoke today, joined to smoke under the plan."""
    left, right, top, row = 190, 700, 84, 26
    bottom = top + row * len(rooms)
    x = lambda share: left + (right - left) * share
    body = [_dot(22, 50, NOW), _text(34, 54, "today"),
            _dot(92, 50, PLAN), _text(104, 54, "with the plan"),
            _text(right, 54, "indoor smoke as a share of outdoor", "end")]
    for tick in (0, .25, .5, .75, 1):
        body += [_line(x(tick), top - 8, x(tick), bottom),
                 _text(x(tick), bottom + 18, f"{tick:.0%}", "middle")]
    for n, (room, o) in enumerate(ranked(rooms, picks)):
        y, now, then = top + row * (n + .5), room.ratio(), room.ratio(o.cadr)
        tip = f"{room.name}: {now:.0%} today, {then:.0%} with the plan. {kit_list(o)}"
        body.append(_text(left - 14, y + 4, room.name, "end", INK))
        if o.kits:
            body += [_line(x(then), y, x(now), y, PLAN, 2, 'opacity="0.4"'),
                     _dot(x(now), y, NOW, tip), _dot(x(then), y, PLAN, tip),
                     _text(x(then) - 12, y + 4, f"{then:.0%}", "end", INK)]
        else:
            body += [_dot(x(now), y, NOW, tip), _text(x(now) + 12, y + 4, "no cleaner")]
    return _svg(720, bottom + 34, "Which rooms get cleaner air", body)


def curve_chart(ours, simple, budget, today):
    """Share of smoke exposure avoided at every budget, against common sense."""
    left, right, top, bottom = 60, 560, 70, 300
    last = ours[-1][0] or 1
    avoided = lambda dose: 1 - dose / today
    ceiling = max(.1, -(-avoided(min(d for _, d in ours + simple)) * 10 // 1) / 10)
    x = lambda cost: left + (right - left) * cost / last
    y = lambda share: bottom - (bottom - top) * share / ceiling
    body = [_text(16, 52, "smoke exposure avoided, by budget")]
    for n in range(0, round(ceiling * 10) + 1, 2):
        body += [_line(left, y(n / 10), right, y(n / 10)),
                 _text(left - 10, y(n / 10) + 4, f"{n * 10}%", "end")]
    for n in range(5):
        body.append(_text(x(last * n / 4), bottom + 20, f"{last * n / 4:,.0f}", "middle"))
    body += [_line(x(budget), top, x(budget), bottom, MUTED, 1, 'stroke-dasharray="3 4"'),
             _text(x(budget) + 6, bottom - 8, "your budget")]
    ends = [y(avoided(ours[-1][1])), y(avoided(simple[-1][1]))]
    ends[1] = max(ends[1], ends[0] + 18)  # keep the two labels apart
    for (points, color, name), label_y in zip(
            ((ours, PLAN, "breathable"), (simple, NOW, "busiest rooms first")), ends):
        path = " ".join(f"{x(c):.1f},{y(avoided(d)):.1f}" for c, d in points)
        body += [f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2"/>',
                 _text(right + 8, label_y + 4, name, fill=INK)]
        dose = [d for c, d in points if c <= budget][-1]
        body.append(_dot(x(budget), y(avoided(dose)), color,
                         f"{name}: {avoided(dose):.0%} avoided for {budget:,}"))
    return _svg(720, 336, "What each budget buys", body)


# ---------- printable page ----------

def html(rooms, picks, facts, charts):
    rows = "".join(
        f"<tr><td>{escape(r.name)}<td>{escape(kit_list(o))}"
        f"<td>{facts['outdoor'] * r.ratio():.0f}<td>{facts['outdoor'] * r.ratio(o.cadr):.0f}"
        f"<td>{r.people:g}<td>{r.hours:g}<td>{r.weight:g}"
        for r, o in ranked(rooms, picks))
    buy = "".join(f"<li>{n} x {escape(k)}" for k, n in shopping(picks).items())
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Clean air plan</title>
<style>
  body {{ font: 16px/1.5 {FONT}; color: {INK}; max-width: 720px; margin: 2rem auto; padding: 0 1rem }}
  h1 {{ font-size: 1.5rem; line-height: 1.25 }} h2 {{ font-size: 1.1rem; margin-top: 2rem }}
  svg {{ width: 100%; height: auto }} .wide {{ overflow-x: auto }}
  table {{ border-collapse: collapse; width: 100%; font-size: .9rem }}
  th, td {{ text-align: left; padding: .35rem .5rem; border-bottom: 1px solid {GRID} }}
  .note {{ color: {MUTED}; font-size: .9rem }}
</style>
<h1>{escape(facts['headline'])}</h1>
<p>{escape(facts['compare'])} {escape(facts['worst'])}</p>
<h2>To buy ({facts['cost']:,})</h2><ul>{buy or '<li>nothing'}</ul>
{charts[0]}
<h2>Where everything goes</h2>
<div class="wide"><table>
<tr><th>Room<th>Put here<th>PM2.5 now<th>PM2.5 with plan<th>People<th>Hours<th>Weight
{rows}
</table></div>
<p class="note">PM2.5 is in &micro;g/m&sup3; when it is {facts['outdoor']:g} outdoors.</p>
{charts[1]}
<h2>Before you rely on this</h2>
<ul class="note">
<li>{escape(facts['assume'])}
<li>Keep doors and windows shut and run cleaners the whole time a room is in use.
<li>For home-made units use a box fan made in 2012 or later, and do not leave children alone with one running.
<li>Replace filters that look dark or smell of smoke. Heavy smoke can ruin a filter quickly.
<li>Check a few rooms with a PM2.5 sensor. If a reading disagrees, enter it in the ratio column and run this again.
</ul></html>
"""
