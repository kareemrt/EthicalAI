"""Combine many workers' JSON summaries into one collective picture.

Each worker shares only their aggregate summary (`takehome analyze --json`),
never their raw trips, so an organizer can make the case for a group without
collecting anyone's location history.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median


def load_summaries(paths: list[str | Path]) -> list[dict]:
    out = []
    for p in paths:
        data = json.loads(Path(p).read_text(encoding="utf-8"))
        if "total" not in data or "weeks" not in data:
            raise ValueError(f"{p}: not a takehome summary")
        out.append(data)
    return out


def pool(summaries: list[dict]) -> dict:
    n = len(summaries)
    hourly = [s["total"]["net_hourly"] for s in summaries]
    waiting = [s["total"]["waiting_share"] for s in summaries]
    below = [s for s in summaries
             if any(w["net_hourly"] < s["settings"]["min_wage"] for w in s["weeks"])]
    changes = [s["monthly_change"] for s in summaries if s.get("monthly_change") is not None]
    takes = [s["total"]["take_rate"] for s in summaries if s["total"].get("take_rate") is not None]
    return {
        "workers": n,
        "hours": round(sum(s["total"]["hours"] for s in summaries), 1),
        "median_net_hourly": round(median(hourly), 2),
        "workers_with_week_below_min": len(below),
        "median_waiting_share": round(median(waiting), 4),
        "median_monthly_change": round(median(changes), 4) if changes else None,
        "workers_with_falling_pay": sum(c <= -0.01 for c in changes),
        "median_take_rate": round(median(takes), 4) if takes else None,
    }


def pool_text(p: dict) -> str:
    lines = [
        f"{p['workers']} workers · {p['hours']:,} working hours",
        f"Median net pay: ${p['median_net_hourly']:.2f}/hour after vehicle costs",
        f"{p['workers_with_week_below_min']} of {p['workers']} had at least one week below minimum wage",
        f"Median unpaid waiting: {p['median_waiting_share']:.0%} of working time",
    ]
    if p["median_monthly_change"] is not None:
        lines.append(f"Median change in same-work pay: {p['median_monthly_change']:+.1%} per 4 weeks "
                     f"({p['workers_with_falling_pay']} workers saw pay fall)")
    if p["median_take_rate"] is not None:
        lines.append(f"Median platform take rate: {p['median_take_rate']:.0%}")
    return "\n".join(lines)
