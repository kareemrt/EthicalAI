# breathable

**When wildfire smoke arrives and there are not enough air cleaners, decide which rooms get them.**

Smoke from wildfires and other landscape fires is linked to an estimated [1.53 million deaths a year][lancet]. The usual
advice is to go indoors, but smoke follows: in ten Washington State schools, indoor PM2.5 averaged
[58% of outdoor levels in classrooms without air cleaners and 42% in those with them][epa].

A home-made cleaner (a box fan with furnace filters taped to it) costs [about $45 to $75 in parts][diy]. Most schools,
shelters and care homes still can't put one everywhere. breathable takes two spreadsheets, your rooms and the cleaners
you could buy, and tells you **what to buy, where to put it, and who still goes without**.

It is plain Python with no dependencies, runs offline in under a second, and shows its working.

## An example school

This 16-room school is made up. The air cleaners use published test results and prices. The budget is $600.

<img src="docs/rooms.svg" alt="Chart of 16 rooms. Ten get an air cleaner and drop to between 24% and 37% of outdoor smoke. Six get none." width="720">

The plan avoids an estimated **41%** of the smoke people would breathe indoors. It buys eight two-filter units and only
two of the larger four-filter ones, because ten rooms with a decent cleaner beat eight rooms with a better one.

<img src="docs/curve.svg" alt="Line chart of smoke exposure avoided by budget. breathable stays at or above the busiest-rooms-first plan at every budget." width="720">

**Common sense gets you most of the way.** Sharing out one kind of cleaner to the busiest rooms first would avoid 36%.
Careful placement adds about five points here, for the same money. If you have no time to run anything, do that.

### Who goes without?

The lowest total can leave a small or hard-to-clean room with nothing. `--goal worst` helps the smokiest room first instead:

| $600 spent to… | Smoke avoided | Smokiest room in use | Rooms with no cleaner |
|---|--:|--:|---|
| *(nothing bought)* | 0% | 80% of outdoor | all 16 |
| cut the `total` | 41% | 65% | nurse's room, dining hall, gym, staff room, library, front office |
| help the `worst` room | 23% | 54% | Years 3 to 6, library, front office |

Neither answer is the right one for everybody. The tool shows the trade-off; people who know the building should choose.
Here, for instance, you might skip the gym during smoke rather than spend two large units on it.

## Quick start

Needs Python 3.10 or newer. Nothing to install.

```bash
cd breathable

# What should we buy, and where does it go?
python -m breathable examples/school/rooms.csv examples/school/kits.csv --budget 600

# The same, plus a report you can print or email.
python -m breathable examples/school/rooms.csv examples/school/kits.csv --budget 600 --html plan.html
```

```text
This plan avoids 41% of the smoke people would breathe indoors, for 588.
Giving cleaners to the busiest rooms first would avoid 36% on the same budget.
Smokiest room in use: 80% of outdoor levels today, 65% with the plan.

Room                  Now  Plan  Put here
Portable classroom    120    55  1 x Box fan + 2 filters (wedge)
Nursery                98    40  1 x Box fan + 4 filters (Corsi-Rosenthal)
Reception class        98    44  1 x Box fan + 4 filters (Corsi-Rosenthal)
...
```

| Option | Meaning | Default |
|---|---|--:|
| `--budget` | what you can spend | required |
| `--goal` | `total` or `worst`, as above | `total` |
| `--max-per-room` | most cleaners in one room, for noise and space | 2 |
| `--real-world` | share of the rated CADR you expect in use | 0.6 |
| `--outdoor` | outdoor PM2.5 to show results for, in µg/m³ | 150 |
| `--html FILE`, `--svg DIR` | write a printable report, or just the charts | |

## Your own building

**`rooms.csv`** needs four columns. The rest are optional, and blank cells use the default.

| Column | Meaning |
|---|---|
| `room`, `people`, `hours`, `area_m2` | name, usual number of people, hours a day it is in use, floor area |
| `height_m` | ceiling height (2.7) |
| `air` | `windows` for no air conditioning (default), `aircon` for a cooled room |
| `ratio` | **measured** indoor PM2.5 ÷ outdoor PM2.5, before adding cleaners. Include this if you can |
| `ach` | air changes per hour, if someone has measured them |
| `existing_cadr` | m³/h from cleaners already there. Ignored if `ratio` is given |
| `weight` | how much a person here counts, e.g. 2 for people with asthma or very young children (1) |

**`kits.csv`** has `kit`, `cadr_m3h` and `cost` (whole numbers, any currency). CADR, the clean air delivery rate, is
printed on most air cleaners. For CFM, multiply by 1.7. For square feet, divide by 10.8.

*Already own a set of identical cleaners?* List that one kit with a cost of 1 and set the budget to the number you have.

## How it works

```mermaid
flowchart LR
    R[rooms.csv] --> M["model.py<br/>how smoky is each room,<br/>with and without a cleaner?"]
    K[kits.csv] --> M
    M --> S["solve.py<br/>best option per room<br/>within the budget"]
    S --> P["report.py<br/>text, charts, printable page"]
```

**The room.** Smoke leaks in with outdoor air, and leaves by settling, by being carried out, or through a cleaner:

```text
                   penetration × air changes
indoor/outdoor = ───────────────────────────────────
                 air changes + settling + CADR/volume
```

The first cleaner in a room does more than the second, and the same cleaner does more in a small room than a hall.
Exposure is that ratio × people × hours × weight.

**The choice.** Each room gets one option: nothing, or a set of cleaners. Picking the best options within a budget is a
knapsack problem, solved exactly by dynamic programming. A 100-room site with a 5,000 budget takes well under a second.

**No machine learning.** The physics is known, and people should be able to check why a room was passed over.

## Can you trust it?

| Check | Result |
|---|---|
| Room equation against a [published wildfire bedroom model][stinson] | same indoor levels within 1 µg/m³ and same cleaner effectiveness (0.88 to 0.95) |
| Default rooms against [measurements in 50 day-care classrooms][daycare] | same average indoor/outdoor ratios (0.65 and 0.47). The defaults come from this study, so this is a consistency check |
| Solver against trying every possible plan | same answer for both goals, in 60 random small cases |

These run with `python -m unittest discover tests`. They show that the sums are right, **not** that your rooms behave like
the average room. The tool has not been trialled in a real building.

## Limits, and using it safely

- **Measure if you can.** Rooms vary a lot, even within one building. A PM2.5 sensor reading in the `ratio` column is
  worth more than any default here. The day-care figures come from Singapore; your building may leak differently.
- **Cleaners underperform their ratings.** The example's four-filter unit tested at [401 CFM (681 m³/h)][diy] in one lab, but seven
  built by first-timers managed [313 to 396 m³/h][stinson]. That is why the default counts only 60%. In this
  example, the plan stays within one point of the best even if the true figure is 30% or 100%.
- **Filters wear out.** In [one lab test][diy], a filter heavily loaded with smoke lost nearly all its effect. In
  [another study][longevity], units used daily in ordinary air kept at least 60% after 40 weeks. Budget for spare
  filters; the plan does not.
- **It covers smoke particles only,** not gases, carbon monoxide, heat or infection. In hot weather, closing windows can
  be more dangerous than smoke. Someone has to weigh that up.
- **Fan safety.** For home-made units, the EPA says to use [box fans made in 2012 or later][safety] and not to leave children
  unattended with one running.
- **`weight` is a value judgement.** Agree it openly. The report prints it beside every room.

## Codebase

```text
breathable/
├── breathable/
│   ├── cli.py        command line: reads options, prints the plan
│   ├── model.py      rooms, cleaners, the smoke equation, CSV loading
│   ├── solve.py      the two goals, and the common-sense plan to compare with
│   ├── report.py     text output, SVG charts, printable HTML
│   └── __main__.py   lets you run `python -m breathable`
├── examples/school/  a made-up school and three real cleaner designs
├── docs/             the charts above, made with `--svg docs`
├── tests/            physics, solver and command-line checks
└── pyproject.toml    optional install: `pip install .`
```

To change how a room behaves, edit `Room.ratio` in `model.py`. To add a goal, write a function that returns a `Plan` and
list it in `GOALS` in `solve.py`; the command line picks it up.

## Sources

- Deaths from landscape fire smoke, 2000 to 2019: [Xu et al., *The Lancet*, 2024][lancet]
- Washington school classrooms: [EPA grant progress report, 2024][epa] (not peer reviewed)
- Cleaner designs, CADR and 2022 parts costs: [*Indoor Air*, 2022][diy]
- First-time builders, and the bedroom model: [Stinson et al., *Indoor Environments*, 2024][stinson]
- Wear over 40 weeks: [*Environmental Science: Processes & Impacts*, 2025][longevity]
- Air changes, settling and indoor/outdoor ratios: [*Indoor Air*, 2020][daycare]

[lancet]: https://doi.org/10.1016/S0140-6736(24)02251-7
[epa]: https://cfpub.epa.gov/ncer_abstracts/index.cfm/fuseaction/display.abstractDetail/abstract_id/11199/report/2024
[diy]: https://pmc.ncbi.nlm.nih.gov/articles/PMC9828579
[stinson]: https://doi.org/10.1016/j.indenv.2024.100023
[longevity]: https://doi.org/10.1039/d4em00406j
[daycare]: https://doi.org/10.1111/ina.12679
[safety]: https://www.epa.gov/air-research/research-diy-air-cleaners-reduce-wildfire-smoke-indoors
