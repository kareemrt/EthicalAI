# coolreach

**Place cooling centres where the people most at risk can actually walk to them.**

Heat kills an estimated [489,000 people a year][who], and older people are among those most at risk. Cooling centres
help only those who can get to one. Across 81 US cities, about [11% of residents][adams] lived within a half-mile walk of
a centre, and people aged 65 and over were under-represented among them.

coolreach takes two spreadsheets, one of where people live and one of possible sites, and answers three questions:

1. **Who can walk to a centre today?**
2. **Which sites should open next, and in what order?**
3. **Which neighbourhoods would still be left out?**

It is for city heat officers, public health teams, charities and residents making the case for a centre nearby.
It is plain Python with no dependencies, runs offline in about a second, and shows its working.

## Phoenix, Arizona, on real data

<img src="docs/map.svg" alt="Map of Phoenix. Most areas are out of reach of a cooling centre. Ten numbered schools would extend cover." width="760">

Of 189,570 residents aged 65 and over, an estimated **2.6%** live within an 800 m walk of a listed indoor centre.
Opening ten well-placed public schools would raise that to **6.7%**, about two and a half times as many people.
No other choice of ten schools could add more than about 1% beyond that.

<img src="docs/groups.svg" alt="Bar chart of the share of older residents within reach in each Phoenix village, now and after ten new sites." width="760">

Five villages would still have nobody within reach. That is the trade-off `--goal fair` is for:

| Ten new sites chosen to… | People reached | Villages with nobody in reach |
|---|--:|--:|
| *(today)* | 4,936 | 5 |
| reach the `most` people | 12,682 | 5 |
| be `fair` to poorly served villages | 12,206 | 3 |

> **Read this as a demonstration, not a verdict on Phoenix.** The site list was downloaded on 23 December 2026, outside
> the May to September heat season, so summer cover is probably better than shown. Schools are candidates only because
> their locations are public. Nobody has checked whether they are available or suitable.

## Quick start

Needs Python 3.10 or newer. Nothing to install.

```bash
cd coolreach

# Who is covered today?
python -m coolreach examples/phoenix/areas.csv examples/phoenix/sites.csv -k 0

# Which ten sites should open next? Also write a report you can open in a browser or email.
python -m coolreach examples/phoenix/areas.csv examples/phoenix/sites.csv -k 10 --html report.html
```

```text
2.6% of 189,570 people at risk can walk to an open centre. 10 more sites would make it 6.7%.
Walk: up to 800 m. Goal: most. Open now: 59 sites.

Open next, in this order
  1. Orangewood Elementary School                  +1,133 people
  2. Lakeview Elementary School                      +963 people
  3. Ignacio Conchos Elementary School               +747 people
  ...
These sites add at least 99% of what the best possible choice could add.
```

| Option | Meaning | Default |
|---|---|---|
| `-k N` | New sites to open. `0` only checks what exists | `5` |
| `--goal most\|fair` | Reach the most people, or favour poorly served groups | `most` |
| `--walk M` | Longest walk, in metres | `800` (about 10 minutes) |
| `--detour X` | Street distance divided by straight-line distance | `1.3` |
| `--html FILE` | One-file report with map, charts and tables | |
| `--svg FOLDER` | The map and chart as separate images | |
| `--json` | Machine-readable output | |

## Use it for your town

**`areas.csv`**: one row per small area. Smaller areas give better answers.

| id | group | lat | lon | people |
|---|---|--:|--:|--:|
| 040130820021 | Maryvale | 33.50387 | -112.28020 | 210 |

`people` is whoever you want to reach: older residents, households without a car, people living alone.
`group` is the district or ward you want fairness judged on.

**`sites.csv`**: one row per centre or candidate building.

| id | name | lat | lon | open |
|---|---|--:|--:|---|
| lib-1 | Central Library | 33.46 | -112.07 | yes |
| sch-7 | Hill Street School | 33.47 | -112.09 | no |

For another US city, adapt [`examples/phoenix/build.py`](examples/phoenix/build.py). It builds both files from public
sources, and the Census and CDC downloads exist for every state. The same method works for other things people must walk
to, such as water points, warm rooms or clinics.

## How it works

```mermaid
flowchart LR
    A[areas.csv<br/>where people live] --> R[Reach table<br/>who can walk where]
    S[sites.csv<br/>open and candidate] --> R
    R --> G[Greedy pick<br/>best next site, k times]
    G --> W[Swap<br/>trade sites while it helps]
    W --> C[Certify<br/>compare with an upper limit]
    C --> O[Text, HTML, SVG, JSON]
```

- **Reach.** An area counts as reached if its population centre is within the walk limit of an open site.
- **Pick and swap.** Add the site that helps most, repeat, then trade sites while that improves the total.
- **Certify.** No plan can beat current cover plus the `k` largest gains still on offer. Comparing with that limit gives
  the "at least 99% of the best possible" line. The tests check this promise against every possible plan in 80 small cases.
- **Fair goal.** Each group scores `sqrt(group size × people reached)`, so an extra person counts for more where few are
  covered. The guarantee still holds, but it applies to that score.

## Codebase

```text
coolreach/
├── README.md
├── pyproject.toml
├── coolreach/
│   ├── model.py       Reads and checks the CSVs, measures walks
│   ├── solve.py       Chooses sites and certifies the choice
│   ├── report.py      Summary, text, SVG charts, HTML page
│   ├── cli.py         Command-line options
│   ├── __init__.py    Version
│   └── __main__.py    Lets `python -m coolreach` work
├── examples/phoenix/
│   ├── areas.csv      1,037 census block groups
│   ├── sites.csv      59 open centres, 276 candidate schools
│   └── build.py       Rebuilds both files from public data
├── docs/              Images in this README
└── tests/             Run with: python -m unittest discover tests
```

Data flows one way: `model → solve → report`, with `cli` joining them. To add a goal, edit `_Scorer` in `solve.py`.

## Limits

- **Walks are estimates.** Distance is straight-line × 1.3. It cannot see freeways, canals, missing pavements or shade.
- **Areas are all-or-nothing.** Everyone in a block group is placed at its centre, so small-area figures are rough.
- **Older residents are estimated** from each census tract's 65+ share, applied to its block groups.
- **Not modelled:** capacity, opening hours, transport and cost. Eight hundred metres may be too far in extreme heat;
  try `--walk 400`.
- **Age is one risk among several.** In the Phoenix area, [about half of heat-related deaths over two years][ktar] were
  of people experiencing homelessness, whom census-based counts can miss. Use local knowledge alongside this tool.
- **It suggests, people decide.** Ask residents and site owners before acting on a list.

Input files hold area totals, never individuals, and nothing leaves your computer.

## Sources

- Heat deaths: [WHO, Heat and health][who]
- Cooling centre access: [Adams et al., *Public Health Reports*, 2023][adams]
- Homelessness and heat deaths: [KTAR News on Maricopa County's figures][ktar]
- Population centres: [US Census Bureau, 2020 block groups](https://www2.census.gov/geo/docs/reference/cenpop2020/blkgrp/)
- Share aged 65+: [CDC/ATSDR Social Vulnerability Index 2022](https://svi.cdc.gov/)
- Open centres: [Maricopa Association of Governments, Heat Relief Network](https://hrn.azmag.gov/). MAG does not vouch for
  accuracy, so check a site before relying on it.
- Villages and schools: [City of Phoenix](https://www.phoenixopendata.com/)

**In danger from heat now?** Call your local emergency number. In Arizona, dial 211 to find a cooling centre.

[who]: https://www.who.int/news-room/fact-sheets/detail/climate-change-heat-and-health
[adams]: https://pmc.ncbi.nlm.nih.gov/articles/PMC10576472
[ktar]: https://ktar.com/arizona-health-news/heat-related-deaths-2025-phx
