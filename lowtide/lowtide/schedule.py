"""Find the lowest-carbon time to run a job within a deadline."""

import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median


@dataclass(frozen=True)
class Slot:
    start: datetime
    g: float              # gCO2e per kWh during this slot


@dataclass(frozen=True)
class Plan:
    series: list[Slot]
    step: timedelta
    chosen: list[int]     # indices into series, ascending
    baseline: list[int]   # "run it right now"
    contiguous: bool

    @property
    def avg(self) -> float:
        return _mean(self.series, self.chosen)

    @property
    def baseline_avg(self) -> float:
        return _mean(self.series, self.baseline)

    @property
    def saving(self) -> float:
        """Fractional reduction in carbon intensity versus running now."""
        return 1 - self.avg / self.baseline_avg if self.baseline_avg else 0.0

    @property
    def start(self) -> datetime:
        return self.series[self.chosen[0]].start

    @property
    def end(self) -> datetime:
        return self.series[self.chosen[-1]].start + self.step

    def runs(self) -> list[tuple[datetime, datetime]]:
        """Chosen slots merged into continuous (start, end) runs."""
        out = []
        for i in self.chosen:
            t = self.series[i].start
            if out and out[-1][1] == t:
                out[-1] = (out[-1][0], t + self.step)
            else:
                out.append((t, t + self.step))
        return out


def plan(series: list[Slot], duration_h: float, deadline_h: float | None = None,
         interruptible: bool = False) -> Plan:
    """Pick the slots that minimise average intensity.

    Contiguous jobs get the best sliding window (O(n) via prefix sums).
    Interruptible jobs (checkpointed training, batch inference) get the
    cleanest individual slots, which is never worse.
    """
    if len(series) < 2:
        raise ValueError("need at least two intensity readings")
    series = sorted(series, key=lambda s: s.start)
    step = timedelta(seconds=median(
        (b.start - a.start).total_seconds() for a, b in zip(series, series[1:])))
    need = math.ceil(timedelta(hours=duration_h) / step)
    limit = len(series)
    if deadline_h is not None:
        horizon = series[0].start + timedelta(hours=deadline_h)
        limit = sum(1 for s in series if s.start + step <= horizon)
    if need < 1:
        raise ValueError("duration must be positive")
    if need > limit:
        raise ValueError(f"a {duration_h:g} h job does not fit in the "
                         f"{limit * step / timedelta(hours=1):g} h available")

    baseline = list(range(need))
    if interruptible:
        chosen = sorted(sorted(range(limit), key=lambda i: series[i].g)[:need])
    else:
        prefix = [0.0]
        for s in series[:limit]:
            prefix.append(prefix[-1] + s.g)
        best = min(range(limit - need + 1), key=lambda i: prefix[i + need] - prefix[i])
        chosen = list(range(best, best + need))
    return Plan(series, step, chosen, baseline, not interruptible)


def _mean(series, idx):
    return sum(series[i].g for i in idx) / len(idx)
