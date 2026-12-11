"""Output: terminal text, a Markdown footprint card, JSON, and an SVG chart."""

import json
from datetime import timedelta
from html import escape

from .footprint import Footprint, fmt
from .schedule import Plan

BARS = "▁▂▃▄▅▆▇█"


# ── footprint ────────────────────────────────────────────────────────────────

def _workload_line(fp: Footprint) -> str:
    w = fp.workload
    how = f"for {fmt(w.hours)} h" if w.hours is not None else (
        f"≈ {fmt(w.wall_hours)} h ({w.mode}: {_sci(w.flops)} FLOPs at "
        f"{w.effective_mfu:.0%} MFU)")
    return f"{w.count} × {w.gpu_name} {how}  ·  {fmt(w.gpu_hours)} GPU-hours"


def footprint_text(fp: Footprint, compare: list[Footprint] = ()) -> str:
    w = fp.workload
    lines = [
        "lowtide · footprint estimate",
        f"  Workload  {_workload_line(fp)}",
        f"  Energy    {fmt(fp.kwh)} kWh   ({w.draw:.0%} of {w.watts} W, PUE {w.pue:.2f})",
        f"  Carbon    {fmt(fp.kg_co2e)} kg CO2e   @ {fmt(fp.intensity)} g/kWh, {fp.grid}",
        f"  Water     {fmt(fp.water_l)} L on-site cooling   (WUE {fp.wue} L/kWh)",
        "",
        *(f"  ≈ {e}" for e in fp.equivalents()),
    ]
    if compare:
        lines += ["", "  Same job on other grids (annual averages):"]
        top = max(c.kg_co2e for c in compare) or 1
        for c in sorted(compare, key=lambda c: c.kg_co2e):
            bar = "█" * max(1, round(24 * c.kg_co2e / top))
            delta = c.kg_co2e / fp.kg_co2e - 1 if fp.kg_co2e else 0
            lines.append(f"    {c.grid:<16} {fmt(c.kg_co2e):>8} kg  {delta:+5.0%}  {bar}")
    return "\n".join(lines)


def footprint_card(fp: Footprint) -> str:
    """A Markdown table to paste into a model card or paper appendix."""
    w = fp.workload
    rows = [
        ("Hardware", f"{w.count} × {w.gpu_name}"),
        ("Compute", f"{fmt(w.gpu_hours)} GPU-hours"
                    + (f" ({_sci(w.flops)} FLOPs, {w.effective_mfu:.0%} MFU)" if w.flops else "")),
        ("Energy", f"{fmt(fp.kwh)} kWh (PUE {w.pue:.2f}, {w.draw:.0%} avg. draw)"),
        ("Carbon intensity", f"{fmt(fp.intensity)} gCO2e/kWh ({fp.grid})"),
        ("Emissions", f"**{fmt(fp.kg_co2e)} kg CO2e**"),
        ("Cooling water", f"{fmt(fp.water_l)} L (WUE {fp.wue} L/kWh)"),
    ]
    out = ["## Environmental impact", "", "| | |", "|---|---|"]
    out += [f"| {k} | {v} |" for k, v in rows]
    out += ["", "_Estimated with [lowtide](https://github.com/kareemrt/EthicalAI/tree/main/lowtide); "
            "location-based, operational emissions only (excludes embodied hardware carbon)._"]
    return "\n".join(out)


def footprint_json(fp: Footprint) -> str:
    w = fp.workload
    return json.dumps({
        "gpu": w.gpu, "count": w.count, "gpu_hours": round(w.gpu_hours, 3),
        "flops": w.flops, "pue": w.pue, "draw": w.draw,
        "kwh": round(fp.kwh, 3), "intensity_g_per_kwh": fp.intensity, "grid": fp.grid,
        "kg_co2e": round(fp.kg_co2e, 3), "water_l": round(fp.water_l, 3),
    }, indent=2)


# ── schedule ─────────────────────────────────────────────────────────────────

def plan_text(p: Plan, source: str, kwh: float | None = None) -> str:
    s, hour = p.series, timedelta(hours=1)
    span = f"{_t(s[0].start, True)} → {_t(s[-1].start + p.step, True)} UTC"
    dur = len(p.chosen) * p.step / hour
    base = p.baseline
    lines = [
        f"lowtide · schedule   ({source})",
        f"  Forecast  {len(s)} × {int(p.step / timedelta(minutes=1))} min slots, {span}",
        f"  Job       {fmt(dur)} h, {'contiguous' if p.contiguous else 'interruptible'}",
        "",
        f"  Run now   {_t(s[base[0]].start, True)} – {_t(s[base[-1]].start + p.step)}"
        f"   avg {fmt(p.baseline_avg)} g/kWh",
    ]
    runs = p.runs()
    label = "Best" if len(runs) == 1 else f"Best ×{len(runs)}"
    for i, (a, b) in enumerate(runs[:6]):
        head = f"  {label:<9} " if i == 0 else " " * 12
        tail = f"   avg {fmt(p.avg)} g/kWh   ▼ {p.saving:.0%} cleaner" if i == 0 else ""
        lines.append(f"{head}{_t(a, True)} – {_t(b)}{tail}")
    if len(runs) > 6:
        lines.append(" " * 12 + f"… and {len(runs) - 6} more")
    if kwh:
        saved = kwh * (p.baseline_avg - p.avg) / 1000
        lines.append(f"  Saves     {fmt(saved)} kg CO2e on {fmt(kwh)} kWh")
    spark, marks = sparkline(p)
    lines += ["", "  " + spark, "  " + marks]
    return "\n".join(lines)


def sparkline(p: Plan, width: int = 72) -> tuple[str, str]:
    """Intensity as block characters, plus a ▲ row under the chosen slots.
    Long series are bucketed so the line fits a terminal."""
    n = len(p.series)
    k = -(-n // width)                               # slots per character
    chosen = set(p.chosen)
    buckets = [range(i, min(i + k, n)) for i in range(0, n, k)]
    vals = [sum(p.series[j].g for j in b) / len(b) for b in buckets]
    lo, hi = min(vals), max(vals)
    spark = "".join(BARS[round((v - lo) / (hi - lo or 1) * 7)] for v in vals)
    marks = "".join("▲" if chosen.intersection(b) else " " for b in buckets)
    return spark, marks.rstrip()


def plan_svg(p: Plan, title: str = "Carbon intensity forecast") -> str:
    """Self-contained SVG line chart; the chosen slots are shaded.
    Adapts to light/dark mode via prefers-color-scheme."""
    W, H, L, R, T, B = 760, 280, 52, 16, 40, 36
    s = p.series
    n = len(s)
    hi = max(x.g for x in s) * 1.1 or 1
    x = lambda i: L + (W - L - R) * i / n
    y = lambda g: T + (H - T - B) * (1 - g / hi)
    chosen = set(p.chosen)

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
             f'font-family="system-ui,-apple-system,Segoe UI,sans-serif" font-size="11">',
             "<style>"
             ".bg{fill:#fff}.ink{fill:#1f2328}.mute{fill:#6e7781}.grid{stroke:#d8dee4}"
             ".line{stroke:#0b6e99;fill:none;stroke-width:2}.area{fill:#0b6e99;opacity:.08}"
             ".pick{fill:#1a7f37;opacity:.22}.now{fill:#cf222e;opacity:.10}"
             "@media (prefers-color-scheme:dark){.bg{fill:#0d1117}.ink{fill:#e6edf3}"
             ".mute{fill:#8d96a0}.grid{stroke:#30363d}.line{stroke:#4cb3e6}"
             ".area{fill:#4cb3e6}.pick{fill:#3fb950;opacity:.28}.now{fill:#f85149;opacity:.16}}"
             "</style>",
             f'<rect class="bg" width="{W}" height="{H}" rx="8"/>',
             f'<text class="ink" x="{L}" y="22" font-size="14" font-weight="600">{escape(title)}</text>',
             f'<text class="mute" x="{W - R}" y="22" text-anchor="end">'
             f'best window {fmt(p.avg)} g/kWh vs {fmt(p.baseline_avg)} now '
             f'(−{p.saving:.0%})</text>']

    # baseline ("run now") and chosen slots
    b0, b1 = p.baseline[0], p.baseline[-1] + 1
    parts.append(f'<rect class="now" x="{x(b0):.1f}" y="{T}" width="{x(b1) - x(b0):.1f}" '
                 f'height="{H - T - B}"/>')
    for a, b in _spans(sorted(chosen)):
        parts.append(f'<rect class="pick" x="{x(a):.1f}" y="{T}" '
                     f'width="{x(b) - x(a):.1f}" height="{H - T - B}"/>')

    # y grid
    step = _nice(hi / 4)
    g = 0
    while g <= hi:
        parts.append(f'<line class="grid" x1="{L}" x2="{W - R}" y1="{y(g):.1f}" y2="{y(g):.1f}"/>'
                     f'<text class="mute" x="{L - 6}" y="{y(g) + 4:.1f}" text-anchor="end">{g:g}</text>')
        g += step
    parts.append(f'<text class="mute" x="12" y="{T + (H - T - B) / 2}" '
                 f'transform="rotate(-90 12 {T + (H - T - B) / 2})" text-anchor="middle">gCO2e/kWh</text>')

    # x labels every 6 hours on the hour
    for i, sl in enumerate(s):
        if sl.start.minute == 0 and sl.start.hour % 6 == 0:
            lab = sl.start.strftime("%a %H:%M") if sl.start.hour == 0 else sl.start.strftime("%H:%M")
            parts.append(f'<text class="mute" x="{x(i):.1f}" y="{H - B + 16}" '
                         f'text-anchor="middle">{lab}</text>')

    # line + area (step-centred points)
    pts = " ".join(f"{x(i + .5):.1f},{y(sl.g):.1f}" for i, sl in enumerate(s))
    parts.append(f'<polygon class="area" points="{x(.5):.1f},{y(0):.1f} {pts} '
                 f'{x(n - .5):.1f},{y(0):.1f}"/>')
    parts.append(f'<polyline class="line" points="{pts}"/>')

    # legend
    lx = L
    for cls, text in (("now", "run now"), ("pick", "lowtide picks")):
        parts.append(f'<rect class="{cls}" x="{lx}" y="{H - 12}" width="10" height="10" rx="2"/>'
                     f'<text class="mute" x="{lx + 14}" y="{H - 3}">{text}</text>')
        lx += 110
    parts.append("</svg>")
    return "\n".join(parts)


# ── helpers ──────────────────────────────────────────────────────────────────

def _t(dt, day=False):
    return dt.strftime("%a %H:%M" if day else "%H:%M")


def _sci(x):
    return f"{x:.2e}".replace("e+", "e") if x else "–"


def _spans(idx):
    out = []
    for i in idx:
        if out and out[-1][1] == i:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return out


def _nice(x):
    mag = 10 ** (len(str(int(x))) - 1) if x >= 1 else 1
    return next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= x)
