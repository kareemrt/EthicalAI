# 🌊 lowtide

**Work out the energy, carbon and water cost of an AI job, then run it when the grid is cleanest.**

`lowtide` is a small command-line tool with no dependencies. It does two things:

1. **`estimate`**: turns a workload ("8 × H100 for 72 h", or "train a 7B model on 2T tokens") into kWh, kg CO2e and litres of cooling water, and prints a footprint card you can paste into a model card or paper.
2. **`schedule`**: reads a carbon-intensity forecast and finds the start time (or, for checkpointed jobs, the set of time slots) inside your deadline that gives the lowest emissions.

<p align="center">
  <img src="docs/schedule.svg" alt="48-hour carbon-intensity forecast for Great Britain. Running a 6-hour job now averages 176 gCO2e/kWh; lowtide's chosen overnight window averages 79 gCO2e/kWh, 55% cleaner." width="760">
</p>

<sub>Real NESO forecast for Great Britain, fetched 11 Dec 2026 (`examples/gb_forecast.csv`). The same 6-hour job is <b>55% cleaner</b> if it starts on Saturday night instead of right now.</sub>

---

## Why this matters

AI is quickly becoming one of the biggest new sources of electricity demand, and most of its footprint is invisible to the people who cause it.

- **Nobody measures it.** Few papers, model cards or internal ML platforms report energy or emissions. Usually the problem isn't reluctance: there's no quick, transparent way to get a number.
- ***When* a job runs matters as much as *where*.** Grid carbon intensity moves a lot during a day. In the forecast above it goes from **77 to 253 gCO2e/kWh (3.3×) in 48 hours**. Much AI work, such as training runs, evaluations, batch inference and embedding backfills, has no reason to start at 9 am sharp.
- **Moving work in time is free.** You don't buy new hardware or offsets, and the model is the same. You just pick a better time.

`lowtide` makes the cost visible in one command and makes the cleaner choice as easy as the default.

## Quick start

```bash
cd lowtide
python -m lowtide estimate --gpu h100 -n 8 --hours 72          # no install needed
pip install -e .                                                # optional: adds `lowtide` command
```

Python 3.10+. Standard library only. Runs offline, except for the optional live UK forecast.

## Usage

### 1. Estimate a footprint

```console
$ lowtide estimate --gpu h100 -n 8 --hours 72 --compare
lowtide · footprint estimate
  Workload  8 × NVIDIA H100 SXM for 72.0 h  ·  576 GPU-hours
  Energy    387 kWh   (80% of 700 W, PUE 1.20)
  Carbon    143 kg CO2e   @ 370 g/kWh, United States avg
  Water     697 L on-site cooling   (WUE 1.8 L/kWh)

  ≈ 573 km driven in an average gasoline car
  ≈ 13.1 days of an average US home's electricity

  Same job on other grids (annual averages):
    Iceland              10.8 kg   -92%  █
    Norway               11.6 kg   -92%  █
    Sweden               15.9 kg   -89%  █
    France               21.7 kg   -85%  ██
    ...
    United States         143 kg    +0%  █████████████
    ...
    India                 275 kg   +92%  ████████████████████████
    South Africa          275 kg   +92%  ████████████████████████
```

Don't know the runtime yet? Describe the model and lowtide works out compute from the standard FLOP counts:

```console
$ lowtide estimate --params 7B --tokens 2T -n 64 --grid fr
  Workload  64 × NVIDIA H100 SXM ≈ 922 h (train: 8.40e22 FLOPs at 40% MFU)  ·  58,982 GPU-hours
  Energy    39,636 kWh   (80% of 700 W, PUE 1.20)
  Carbon    2,220 kg CO2e   @ 56.0 g/kWh, France avg
```

Add `--format md` to get a **footprint card** for model cards and papers, or `--format json` for pipelines:

```markdown
## Environmental impact

| | |
|---|---|
| Hardware | 1 × NVIDIA H100 SXM |
| Compute | 10.0 GPU-hours |
| Energy | 6.72 kWh (PUE 1.20, 80% avg. draw) |
| Carbon intensity | 370 gCO2e/kWh (United States avg) |
| Emissions | **2.49 kg CO2e** |
| Cooling water | 12.1 L (WUE 1.8 L/kWh) |
```

### 2. Schedule a job into the cleanest window

```console
$ lowtide schedule --csv examples/gb_forecast.csv --duration 6 --kwh 400 --svg docs/schedule.svg
lowtide · schedule   (examples/gb_forecast.csv)
  Forecast  97 × 30 min slots, Fri 05:30 → Sun 06:00 UTC
  Job       6.00 h, contiguous

  Run now   Fri 05:30 – 11:30   avg 176 g/kWh
  Best      Sat 23:30 – 05:30   avg 79.1 g/kWh   ▼ 55% cleaner
  Saves     38.8 kg CO2e on 400 kWh

  ▃▄▅▅▆▆▆▆▆▆▆▇▇▇▇█████████▇▇▇▇▇▇▆▆▆▅▅▅▄▄▃▃▂▁▁▁▁▁▁▁▁
                                            ▲▲▲▲▲▲
```

| Option | What it does |
|---|---|
| `--csv FILE` | Any `timestamp,gCO2e/kWh` series, e.g. exported from Electricity Maps, WattTime or your cloud provider. Header and extra columns are fine. |
| `--uk [--region N]` | Live 48 h forecast from the free [NESO Carbon Intensity API](https://carbonintensity.org.uk) (GB national, or DNO region 1–17). |
| `--deadline H` | The job must *finish* within H hours. |
| `--interruptible` | The job can pause and resume (checkpointed training, batch inference). lowtide picks the cleanest individual slots, which is never worse than one window. |
| `--hours / --params …` | Pass a workload instead of `--duration` / `--kwh` and lowtide works out both. |
| `--svg FILE` | Write the chart shown at the top of this page. It adapts to light and dark mode. |

**Put it in a job launcher.** The output is plain text, so a cron job or CI step can read the `Best` line. You can also import the library directly:

```python
from lowtide.sources import fetch_uk
from lowtide.schedule import plan

p = plan(fetch_uk(), duration_h=4, deadline_h=48)
print(p.start, f"{p.saving:.0%} cleaner")
```

## How it works

```mermaid
flowchart LR
    A["Workload<br/>GPU × count × hours<br/><i>or</i> params × tokens"] --> F[footprint.py]
    D[("data.py<br/>GPU power · grid intensity<br/>PUE · WUE defaults")] --> F
    F -->|kWh| E["kg CO2e · litres<br/>equivalents · card"]
    S1["CSV forecast"] --> SR[sources.py]
    S2["NESO live API"] --> SR
    SR -->|time slots| P[schedule.py]
    F -->|duration, kWh| P
    P -->|Plan| R[render.py]
    E --> R
    R --> O1[terminal] & O2[Markdown card] & O3[JSON] & O4[SVG chart]
```

### The method

| Quantity | Formula | Default |
|---|---|---|
| GPU-hours (measured) | `hours × count` | – |
| GPU-hours (derived) | `k · N · D ÷ (peak FLOPS × MFU) ÷ 3600` | k = 6 train, 2 infer; MFU 0.40 / 0.20 |
| Energy (kWh) | `GPU-hours × board W × draw × PUE ÷ 1000` | draw 0.8, PUE 1.2 |
| Carbon (kg CO2e) | `kWh × grid g/kWh ÷ 1000` | annual average for `--grid` |
| Water (L) | `kWh × WUE` | 1.8 L/kWh |

**Scheduling** finds the window with the lowest total intensity. For a contiguous job it slides a window over prefix sums, so it runs in O(n). For an interruptible job it sorts the slots and takes the cleanest *k*. The baseline is always "start now", so the saving it reports is what you actually gain by waiting.

### Assumptions you should know about

lowtide gives an **estimate**. It is meant to be transparent and reproducible, not exact. You can override every default with a flag.

- **Operational emissions only.** It does not include embodied carbon from manufacturing GPUs and servers, which can be a large share of the lifetime total.
- **GPU power only.** CPUs, memory, networking and storage are covered only roughly, through PUE and the draw factor. If you have metered numbers (e.g. from `nvidia-smi`), pass `--kwh` to `schedule` or adjust `--draw`.
- **Location-based accounting.** It uses grid-average intensity, not a provider's market-based claims (renewable PPAs and certificates).
- **The reference tables are rounded.** Grid values are approximate 2023 annual averages (Ember); GPU figures are vendor TDP and dense BF16 peak. Use `--intensity` and `--pue` when you know better.
- **Forecasts can be wrong.** A large saving (say 50%) will hold up to normal forecast error; treat a saving of a few percent as noise.
- **Water is on-site cooling only.** It leaves out water used to generate the electricity.

## Codebase structure

```
lowtide/
├── README.md                 ← you are here
├── pyproject.toml            ← packaging; installs the `lowtide` command (no dependencies)
├── lowtide/
│   ├── __init__.py           ← version
│   ├── __main__.py           ← enables `python -m lowtide`
│   ├── cli.py                ← argparse subcommands: estimate · schedule · gpus · grids
│   ├── data.py               ← reference tables (GPUs, grid intensities) and defaults: the only "magic numbers"
│   ├── footprint.py          ← Workload → Footprint: GPU-hours, kWh, CO2e, water, equivalents
│   ├── schedule.py           ← Slot / Plan, best-window and cleanest-slots search
│   ├── sources.py            ← read CSV forecasts; fetch the NESO live forecast (urllib)
│   └── render.py             ← terminal text, sparkline, Markdown card, JSON, SVG chart
├── tests/
│   └── test_lowtide.py       ← unit and CLI tests (stdlib unittest)
├── examples/
│   └── gb_forecast.csv       ← real 48 h GB forecast snapshot (NESO, CC BY 4.0)
└── docs/
    └── schedule.svg          ← chart generated by `lowtide schedule --svg`
```

**How the pieces depend on each other:** `data` ← `footprint` ← `cli` → `schedule` ← `sources`, and `render` formats everything. The computation modules (`footprint`, `schedule`) do no I/O, so they're easy to test and to import into your own launcher. The library is under 600 lines.

## Development

```bash
python -m unittest discover -s tests -t .      # 14 tests, < 1 s
lowtide gpus                                   # list accelerator presets
lowtide grids                                  # list grid presets
```

To add a GPU or a grid, add one line in `lowtide/data.py`.

## Roadmap

- Adapters for more live forecasts (Electricity Maps, WattTime, ENTSO-E)
- Embodied-carbon add-on, amortized per GPU-hour
- Metered mode: read `nvidia-smi` / DCGM power logs instead of estimating
- A tiny `lowtide wait` command that blocks until the cleanest window starts, for wrapping existing jobs

## Data & credits

- Live and example forecasts: [NESO Carbon Intensity API](https://carbonintensity.org.uk), CC BY 4.0
- Grid averages: [Ember](https://ember-energy.org) yearly electricity data (rounded)
- Equivalents: US EPA (passenger-car emissions), US EIA (household electricity use)
- FLOP-count method: Kaplan et al. (2020), *Scaling Laws for Neural Language Models*

MIT licensed.
