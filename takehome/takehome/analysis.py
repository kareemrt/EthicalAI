"""Turn sessions into the numbers a worker (or an organizer) can act on.

Four questions, each answered in plain language:

1. After expenses, what did I really earn per hour — counting the waiting?
2. How much of my working time was unpaid?
3. Am I being paid less for the same work than I used to be?
4. Can my pay even be explained by the distance and time I worked?
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .trips import Session, Trip


@dataclass(frozen=True)
class Settings:
    min_wage: float = 15.00      # local minimum hourly wage to compare against
    cost_per_mile: float = 0.70  # IRS 2025 business rate: fuel, wear, insurance, depreciation
    max_gap_min: float = 45      # longer gaps end a session (you went home / took a break)


@dataclass
class Period:
    """Totals for one stretch of time (a week, or everything)."""
    label: str
    trips: int = 0
    pay: float = 0.0
    tips: float = 0.0
    miles: float = 0.0
    engaged_min: float = 0.0
    waiting_min: float = 0.0
    fare: float = 0.0             # customer charges, only for trips where known
    pay_with_fare: float = 0.0    # platform pay for those same trips
    expenses: float = 0.0

    def add(self, s: Session, st: Settings) -> None:
        self.trips += len(s.trips)
        self.engaged_min += s.engaged_min
        self.waiting_min += s.waiting_min
        for t in s.trips:
            self.pay += t.pay
            self.tips += t.tips
            self.miles += t.miles
            if t.fare:
                self.fare += t.fare
                self.pay_with_fare += t.pay
        self.expenses = self.miles * st.cost_per_mile

    gross = property(lambda self: self.pay + self.tips)
    net = property(lambda self: self.gross - self.expenses)
    hours = property(lambda self: (self.engaged_min + self.waiting_min) / 60)
    net_hourly = property(lambda self: self.net / self.hours if self.hours else 0.0)
    waiting_share = property(lambda self: self.waiting_min / 60 / self.hours if self.hours else 0.0)
    take_rate = property(lambda self: 1 - self.pay_with_fare / self.fare if self.fare else None)


@dataclass
class PayModel:
    """pay ≈ base + per_mile·miles + per_min·minutes, fitted by least squares."""
    base: float
    per_mile: float
    per_min: float
    r2: float

    def predict(self, t: Trip) -> float:
        return self.base + self.per_mile * t.miles + self.per_min * t.minutes


@dataclass
class Audit:
    settings: Settings
    total: Period
    weeks: list[Period]
    model: PayModel | None
    index: list[float] = field(default_factory=list)  # same-work pay, first week = 100
    monthly_change: float | None = None               # fitted % change per 4 weeks
    findings: list[str] = field(default_factory=list)

    @property
    def weeks_below(self) -> list[Period]:
        return [w for w in self.weeks if w.net_hourly < self.settings.min_wage]


def week_of(s: Session) -> str:
    y, w, _ = s.start.isocalendar()
    return f"{y}-W{w:02d}"


def fit_pay(trips: list[Trip]) -> PayModel | None:
    """Ordinary least squares with three terms, solved via the normal equations."""
    rows = [(1.0, t.miles, t.minutes) for t in trips]
    ys = [t.pay for t in trips]
    if len(rows) < 5:
        return None
    a = [[sum(r[i] * r[j] for r in rows) for j in range(3)] for i in range(3)]
    b = [sum(r[i] * y for r, y in zip(rows, ys)) for i in range(3)]
    coef = _solve3(a, b)
    if coef is None:
        return None
    model = PayModel(*coef, r2=0.0)
    mean = sum(ys) / len(ys)
    ss_tot = sum((y - mean) ** 2 for y in ys)
    ss_res = sum((y - model.predict(t)) ** 2 for t, y in zip(trips, ys))
    model.r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
    return model


def _solve3(a: list[list[float]], b: list[float]) -> list[float] | None:
    m = [row[:] + [v] for row, v in zip(a, b)]
    for col in range(3):
        pivot = max(range(col, 3), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-9:
            return None
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(3):
            if r != col:
                f = m[r][col] / m[col][col]
                m[r] = [x - f * y for x, y in zip(m[r], m[col])]
    return [m[i][3] / m[i][i] for i in range(3)]


def slope(ys: list[float]) -> float:
    """Least-squares slope of ys against 0, 1, 2, ..."""
    n = len(ys)
    if n < 2:
        return 0.0
    mx, my = (n - 1) / 2, sum(ys) / n
    return sum((i - mx) * (y - my) for i, y in enumerate(ys)) / sum((i - mx) ** 2 for i in range(n))


def audit(trips: list[Trip], sessions: list[Session], st: Settings = Settings()) -> Audit:
    total = Period("All weeks")
    by_week: dict[str, Period] = defaultdict(lambda: Period(""))
    for s in sessions:
        total.add(s, st)
        wk = by_week[week_of(s)]
        wk.label = week_of(s)
        wk.add(s, st)
    weeks = [by_week[k] for k in sorted(by_week)]

    result = Audit(st, total, weeks, fit_pay(trips))
    if result.model:
        # Same-work index: what you were paid vs. what the overall model predicts
        # for those exact trips. Controls for trip mix (long vs short jobs).
        actual, expected = defaultdict(float), defaultdict(float)
        for s in sessions:
            for t in s.trips:
                actual[week_of(s)] += t.pay
                expected[week_of(s)] += result.model.predict(t)
        ratios = [actual[w.label] / expected[w.label] for w in weeks if expected[w.label] > 0]
        if ratios:
            result.index = [100 * r / ratios[0] for r in ratios]
        if len(result.index) >= 4:
            result.monthly_change = 4 * slope(result.index) / (sum(result.index) / len(result.index))

    result.findings = findings(result)
    return result


def findings(a: Audit) -> list[str]:
    st, tot, out = a.settings, a.total, []
    below = a.weeks_below
    out.append(
        f"After ${st.cost_per_mile:.2f}/mile in vehicle costs you earned ${tot.net_hourly:.2f}/hour "
        f"across {tot.hours:.0f} working hours (gross ${tot.gross / tot.hours:.2f}/hour)."
        if tot.hours else "No working time found."
    )
    if below:
        out.append(
            f"{len(below)} of {len(a.weeks)} weeks paid less than the ${st.min_wage:.2f} minimum wage "
            f"after expenses (lowest: {min(below, key=lambda w: w.net_hourly).label} at "
            f"${min(w.net_hourly for w in below):.2f}/hour)."
        )
    if tot.waiting_share >= 0.05:
        out.append(
            f"{tot.waiting_share:.0%} of your working time ({tot.waiting_min / 60:.0f} hours) "
            "was unpaid time waiting between jobs."
        )
    if a.monthly_change is not None and abs(a.monthly_change) >= 0.01:
        verb = "fell" if a.monthly_change < 0 else "rose"
        out.append(
            f"Pay for the same work {verb} about {abs(a.monthly_change):.1%} every 4 weeks "
            f"(last week's index: {a.index[-1]:.0f} vs. 100 in week one), after accounting for trip length."
        )
    if a.model and a.model.r2 < 0.6:
        out.append(
            f"Distance and time explain only {a.model.r2:.0%} of the variation in your pay. "
            "The rest is set by factors you can't see."
        )
    if tot.take_rate is not None:
        out.append(f"On trips where the customer's price is known, the platform kept {tot.take_rate:.0%} of it.")
    return out
