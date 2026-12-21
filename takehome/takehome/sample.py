"""Generate a realistic, fully synthetic trip log for demos and tests.

The simulated platform quietly cuts its per-trip rates ~1% a week and nudges
its cut of each fare upward — the pattern takehome is built to surface.
"""
from __future__ import annotations

import csv
import random
from datetime import datetime, timedelta
from pathlib import Path


def generate(weeks: int = 12, seed: int = 7, start: datetime = datetime(2026, 9, 7)) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    for week in range(weeks):
        rate = 1 - 0.016 * week                # the quiet pay cut
        take = 0.30 + 0.008 * week             # the platform's growing share
        for day in rng.sample(range(7), 5):    # five working days a week
            clock = start + timedelta(weeks=week, days=day, hours=rng.choice([7, 11, 16]),
                                      minutes=rng.randint(0, 50))
            for _ in range(rng.randint(8, 13)):
                clock += timedelta(minutes=rng.choice([2, 3, 5, 7, 10, 14, 20, 28]))  # unpaid wait
                miles = round(min(rng.lognormvariate(1.25, 0.6), 22), 1)
                minutes = max(5, round(5 + miles * 2.7 + rng.gauss(0, 3)))
                pay = rate * (2.00 + 0.80 * miles + 0.19 * minutes) * rng.uniform(0.7, 1.3)
                end = clock + timedelta(minutes=minutes)
                rows.append({
                    "start": clock.isoformat(timespec="minutes"),
                    "end": end.isoformat(timespec="minutes"),
                    "pay": f"{pay:.2f}",
                    "tips": f"{rng.choice([0, 0, 0, 1, 2, 3, 5]):.2f}",
                    "miles": miles,
                    "fare": f"{pay / (1 - take * rng.uniform(0.8, 1.2)):.2f}",
                })
                clock = end
    return rows


def write(path: str | Path, **kw) -> int:
    rows = generate(**kw)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return len(rows)
