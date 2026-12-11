"""Turn a workload description into energy, carbon and water."""

from dataclasses import dataclass

from .data import (CAR_KG_PER_KM, DEFAULT_DRAW, DEFAULT_MFU, DEFAULT_PUE,
                   DEFAULT_WUE, GPUS, HOME_KWH_PER_YEAR)


@dataclass(frozen=True)
class Workload:
    """What runs, on what, for how long.

    Give either `hours` (measured wall-clock time) or `params` + `tokens`
    (lowtide derives GPU-hours from the standard 6ND / 2ND FLOP counts).
    """
    gpu: str = "h100"
    count: int = 1
    hours: float | None = None
    params: float | None = None
    tokens: float | None = None
    mode: str = "train"            # "train" (6ND) or "infer" (2ND)
    mfu: float | None = None
    draw: float = DEFAULT_DRAW
    pue: float = DEFAULT_PUE

    def __post_init__(self):
        if self.gpu not in GPUS:
            raise ValueError(f"unknown GPU '{self.gpu}' (see `lowtide gpus`)")
        if self.mode not in DEFAULT_MFU:
            raise ValueError("mode must be 'train' or 'infer'")
        if self.count < 1:
            raise ValueError("count must be at least 1")
        if self.hours is None and not (self.params and self.tokens):
            raise ValueError("give --hours, or both --params and --tokens")
        for name in ("draw", "mfu"):
            v = getattr(self, name)
            if v is not None and not 0 < v <= 1:
                raise ValueError(f"{name} must be in (0, 1]")
        if self.pue < 1:
            raise ValueError("PUE cannot be below 1.0")

    @property
    def gpu_name(self) -> str:
        return GPUS[self.gpu][0]

    @property
    def watts(self) -> int:
        return GPUS[self.gpu][1]

    @property
    def effective_mfu(self) -> float:
        return self.mfu or DEFAULT_MFU[self.mode]

    @property
    def flops(self) -> float | None:
        if not (self.params and self.tokens):
            return None
        return (6 if self.mode == "train" else 2) * self.params * self.tokens

    @property
    def gpu_hours(self) -> float:
        if self.hours is not None:
            return self.hours * self.count
        tflops = GPUS[self.gpu][2]
        return self.flops / (tflops * 1e12 * self.effective_mfu) / 3600

    @property
    def wall_hours(self) -> float:
        return self.gpu_hours / self.count


@dataclass(frozen=True)
class Footprint:
    workload: Workload
    intensity: float      # gCO2e per kWh
    grid: str             # human label for the intensity source
    wue: float = DEFAULT_WUE

    @property
    def kwh(self) -> float:
        w = self.workload
        return w.gpu_hours * w.watts * w.draw * w.pue / 1000

    @property
    def kg_co2e(self) -> float:
        return self.kwh * self.intensity / 1000

    @property
    def water_l(self) -> float:
        return self.kwh * self.wue

    def at(self, intensity: float, grid: str) -> "Footprint":
        """The same workload on a different grid."""
        return Footprint(self.workload, intensity, grid, self.wue)

    def equivalents(self) -> list[str]:
        return [
            f"{fmt(self.kg_co2e / CAR_KG_PER_KM)} km driven in an average gasoline car",
            f"{fmt(self.kwh / HOME_KWH_PER_YEAR * 365)} days of an average US home's electricity",
        ]


def fmt(x: float) -> str:
    """Readable numbers: 3 significant figures, thousands separators."""
    if x == 0:
        return "0"
    if abs(x) >= 100:
        return f"{x:,.0f}"
    if abs(x) >= 10:
        return f"{x:.1f}"
    if abs(x) >= 0.01:
        return f"{x:.2f}"
    return f"{x:.1e}"
