"""Render an Audit as terminal text, a shareable JSON summary, or an HTML report."""
from __future__ import annotations

import json
import math
from html import escape

from . import __version__
from .analysis import Audit, Period

# ── terminal ────────────────────────────────────────────────────────────────

def text(a: Audit) -> str:
    rows = [f"{'Week':<10}{'Trips':>6}{'Hours':>7}{'Net $':>10}{'Net $/h':>9}{'Waiting':>9}{'Index':>7}"]
    for i, w in enumerate(a.weeks):
        idx = f"{a.index[i]:.0f}" if i < len(a.index) else "—"
        flag = "  ← below minimum" if w.net_hourly < a.settings.min_wage else ""
        rows.append(
            f"{w.label:<10}{w.trips:>6}{w.hours:>7.1f}{w.net:>10,.2f}{w.net_hourly:>9.2f}"
            f"{w.waiting_share:>9.0%}{idx:>7}{flag}"
        )
    bullets = "\n".join(f"  • {f}" for f in a.findings)
    return f"TAKEHOME — what you really earned\n\n{bullets}\n\n" + "\n".join(rows)


# ── JSON (aggregates only: safe to share with an organizer or researcher) ──

def _period(p: Period) -> dict:
    return {
        "label": p.label, "trips": p.trips, "hours": round(p.hours, 2),
        "gross": round(p.gross, 2), "expenses": round(p.expenses, 2), "net": round(p.net, 2),
        "net_hourly": round(p.net_hourly, 2), "waiting_share": round(p.waiting_share, 4),
        "take_rate": None if p.take_rate is None else round(p.take_rate, 4),
    }


def summary(a: Audit) -> dict:
    return {
        "takehome": __version__,
        "settings": vars(a.settings),
        "total": _period(a.total),
        "weeks": [_period(w) for w in a.weeks],
        "same_work_index": [round(x, 2) for x in a.index],
        "monthly_change": None if a.monthly_change is None else round(a.monthly_change, 4),
        "pay_explained_r2": None if a.model is None else round(a.model.r2, 4),
        "findings": a.findings,
    }


def to_json(a: Audit) -> str:
    return json.dumps(summary(a), indent=2)


# ── HTML ────────────────────────────────────────────────────────────────────

W, H, PAD_L, PAD_B, PAD_T = 640, 220, 44, 28, 14


def _bars(a: Audit) -> str:
    """Weekly net hourly pay as bars, with the minimum wage as a dashed line."""
    vals = [w.net_hourly for w in a.weeks]
    nice = math.ceil(max(vals + [a.settings.min_wage, 1]) / 10) * 10
    top = nice * 1.1
    y = lambda v: PAD_T + (H - PAD_T - PAD_B) * (1 - max(v, 0) / top)
    step = (W - PAD_L) / len(vals)
    out = []
    for i, (w, v) in enumerate(zip(a.weeks, vals)):
        x, cls = PAD_L + i * step + step * 0.15, "bar low" if v < a.settings.min_wage else "bar"
        out.append(f'<rect class="{cls}" x="{x:.1f}" y="{y(v):.1f}" width="{step * 0.7:.1f}" '
                   f'height="{y(0) - y(v):.1f}" rx="3"><title>{w.label}: ${v:.2f}/h</title></rect>')
        if len(vals) <= 16 or i % 2 == 0:
            out.append(f'<text class="tick" x="{x + step * 0.35:.1f}" y="{H - 8}" text-anchor="middle">'
                       f'{w.label[-3:]}</text>')
    mw = y(a.settings.min_wage)
    out.append(f'<line class="limit" x1="{PAD_L}" x2="{W}" y1="{mw:.1f}" y2="{mw:.1f}"/>')
    out.append(f'<text class="limit-label" x="{W - 4}" y="{mw - 6:.1f}" text-anchor="end">'
               f'minimum wage ${a.settings.min_wage:.2f}</text>')
    out += _axis(nice, y)
    return _svg(out, "Net hourly pay by week, compared with minimum wage")


def _line(a: Audit) -> str:
    """Same-work pay index over time (first week = 100)."""
    vals = a.index
    lo, hi = min(vals + [100]) - 5, max(vals + [100]) + 5
    y = lambda v: PAD_T + (H - PAD_T - PAD_B) * (hi - v) / (hi - lo)
    x = lambda i: PAD_L + 12 + (W - PAD_L - 24) * (i / max(len(vals) - 1, 1))
    pts = " ".join(f"{x(i):.1f},{y(v):.1f}" for i, v in enumerate(vals))
    out = [f'<line class="base" x1="{PAD_L}" x2="{W}" y1="{y(100):.1f}" y2="{y(100):.1f}"/>',
           f'<polyline class="trend" points="{pts}"/>']
    for i, v in enumerate(vals):
        out.append(f'<circle class="dot" cx="{x(i):.1f}" cy="{y(v):.1f}" r="3.5">'
                   f'<title>{a.weeks[i].label}: {v:.1f}</title></circle>')
        if len(vals) <= 16 or i % 2 == 0:
            out.append(f'<text class="tick" x="{x(i):.1f}" y="{H - 8}" text-anchor="middle">'
                       f'{a.weeks[i].label[-3:]}</text>')
    for v in (lo + 5, 100, hi - 5):
        out.append(f'<text class="tick" x="{PAD_L - 8}" y="{y(v) + 4:.1f}" text-anchor="end">{v:.0f}</text>')
    return _svg(out, "Pay for the same work, indexed to the first week")


def _axis(nice: float, y) -> list[str]:
    out = []
    for frac in (0, 0.5, 1):
        v = nice * frac
        out.append(f'<line class="grid" x1="{PAD_L}" x2="{W}" y1="{y(v):.1f}" y2="{y(v):.1f}"/>')
        out.append(f'<text class="tick" x="{PAD_L - 8}" y="{y(v) + 4:.1f}" text-anchor="end">${v:.0f}</text>')
    return out


def _svg(parts: list[str], label: str) -> str:
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(label)}">'
            + "".join(parts) + "</svg>")


def _stat(value: str, label: str, warn: bool = False) -> str:
    return f'<div class="stat{" warn" if warn else ""}"><b>{value}</b><span>{label}</span></div>'


def html(a: Audit, title: str = "Takehome pay audit") -> str:
    t, st = a.total, a.settings
    first, last = a.weeks[0].label, a.weeks[-1].label
    stats = [
        _stat(f"${t.net_hourly:.2f}", "net per hour, after costs", t.net_hourly < st.min_wage),
        _stat(f"{len(a.weeks_below)}/{len(a.weeks)}", "weeks below minimum wage", bool(a.weeks_below)),
        _stat(f"{t.waiting_share:.0%}", "of working time unpaid", t.waiting_share >= 0.25),
    ]
    if a.monthly_change is not None:
        stats.append(_stat(f"{a.monthly_change:+.1%}", "same-work pay, per 4 weeks", a.monthly_change <= -0.01))
    if t.take_rate is not None:
        stats.append(_stat(f"{t.take_rate:.0%}", "of the fare kept by the platform", t.take_rate >= 0.3))

    rows = "".join(
        f'<tr{" class=low" if w.net_hourly < st.min_wage else ""}><td>{w.label}</td><td>{w.trips}</td>'
        f"<td>{w.hours:.1f}</td><td>${w.gross:,.2f}</td><td>${w.expenses:,.2f}</td><td>${w.net:,.2f}</td>"
        f"<td>${w.net_hourly:.2f}</td><td>{w.waiting_share:.0%}</td></tr>"
        for w in a.weeks
    )
    model = (f"<p class=note>Fitted pay rule: <code>${a.model.base:.2f} + ${a.model.per_mile:.2f}/mile + "
             f"${a.model.per_min:.2f}/minute</code> explains {a.model.r2:.0%} of your pay variation.</p>"
             if a.model else "")
    trend = (f"<h2>Pay for the same work</h2><p class=note>Each week's pay divided by what the fitted rule "
             f"predicts for those exact trips, so a week of short trips isn't mistaken for a pay cut. "
             f"Below 100 means the same work paid less than in week one.</p>{_line(a)}{model}"
             if len(a.index) >= 2 else "")

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)}</title>
<style>
:root{{--bg:#f7f6f2;--card:#fff;--ink:#1d1d1b;--mute:#6b6a64;--line:#e3e1da;--bar:#3f7d6e;--low:#c4532d;--accent:#2b5f8a}}
@media (prefers-color-scheme:dark){{:root{{--bg:#151614;--card:#1f201d;--ink:#ecebe6;--mute:#a09f98;--line:#34352f;--bar:#5fa595;--low:#e07a55;--accent:#78aedb}}}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.55 system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:760px;margin:0 auto;padding:32px 16px 56px}}
h1{{font-size:26px;margin:0 0 4px;letter-spacing:-.01em}}
h2{{font-size:17px;margin:36px 0 6px}}
.sub,.note{{color:var(--mute);margin:0 0 12px}} .note{{font-size:13.5px}}
.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:22px 0}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}}
.stat b{{display:block;font-size:22px;font-variant-numeric:tabular-nums}}
.stat span{{color:var(--mute);font-size:12.5px}} .stat.warn b{{color:var(--low)}}
ul.find{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px 14px 34px;margin:0}}
ul.find li{{margin:4px 0}}
svg{{width:100%;height:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}}
.bar{{fill:var(--bar)}} .bar.low{{fill:var(--low)}}
.grid{{stroke:var(--line)}} .base{{stroke:var(--mute);stroke-dasharray:3 4}}
.limit{{stroke:var(--ink);stroke-width:1.5;stroke-dasharray:6 4}}
.limit-label{{fill:var(--ink);font-size:11.5px;font-weight:600}}
.tick{{fill:var(--mute);font-size:11px}}
.trend{{fill:none;stroke:var(--accent);stroke-width:2.5}} .dot{{fill:var(--accent)}}
.table{{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:var(--card)}}
table{{border-collapse:collapse;width:100%;font-size:13.5px;font-variant-numeric:tabular-nums}}
th,td{{padding:7px 10px;text-align:right;border-bottom:1px solid var(--line);white-space:nowrap}}
th:first-child,td:first-child{{text-align:left}} th{{color:var(--mute);font-weight:500}}
tr:last-child td{{border-bottom:0}} tr.low td{{color:var(--low)}}
code{{font-size:12.5px}} footer{{margin-top:36px;color:var(--mute);font-size:12.5px}}
</style></head><body><main>
<h1>{escape(title)}</h1>
<p class=sub>{t.trips:,} trips · {first} to {last} · minimum wage ${st.min_wage:.2f}/h · vehicle cost ${st.cost_per_mile:.2f}/mile</p>
<div class=stats>{"".join(stats)}</div>
<ul class=find>{"".join(f"<li>{escape(f)}</li>" for f in a.findings)}</ul>
<h2>Net hourly pay, by week</h2>
<p class=note>Hours include unpaid waiting between jobs. Red weeks fell below minimum wage after vehicle costs.</p>
{_bars(a)}
{trend}
<h2>Week by week</h2>
<div class=table><table><thead><tr><th>Week</th><th>Trips</th><th>Hours</th><th>Gross</th><th>Costs</th>
<th>Net</th><th>Net/h</th><th>Waiting</th></tr></thead><tbody>{rows}</tbody></table></div>
<footer>Generated locally by takehome {__version__}. No data left this device. Estimates, not legal or tax advice:
waiting before your first job and miles driven between jobs aren't in the log, so real hourly pay is likely lower.</footer>
</main></body></html>
"""
