# firstdig

**Find buried lead water pipes in fewer digs.**

Water utilities in the United States have to find and replace their lead pipes, but [more than 24 million service lines](https://www.nrdc.org/media/epa-now-says-there-arent-9-million-lead-pipes-there-are-4-million-be-skeptical) are still listed as "unknown material". Often the only way to be sure is to dig. EPA says there is [no safe level of lead exposure](https://www.epa.gov/ground-water-and-drinking-water/lead-and-copper-rule-improvements), so each dig that turns up copper is time a family elsewhere keeps drinking through lead.

firstdig learns from the digs a utility has already made and ranks the rest. It is about 500 lines of plain Python with nothing to install, and it runs on a laptop, so resident data stays in the building.

## Does it work?

I tested it on [Norfolk, Virginia's public inventory](https://data.norfolk.gov/d/62wx-9fci), replaying 4,394 real digs from 2026. For each month, the model saw only earlier digs, then ranked that month's lines.

| If you dug only the top quarter of each month's list | Digs that found bad pipe |
|---|---|
| **firstdig** | **27.2%** |
| Oldest pipe first | 17.9% |
| The average dig | 14.6% |

That is 1.86 times the average hit rate (95% range 1.64 to 2.09).

<img src="docs/gains.svg" width="560" alt="Line chart. After a quarter of digs, firstdig has found 46% of bad pipes and oldest-pipe-first has found 31%.">

"Bad pipe" means lead, or galvanized steel that must be replaced because it may have collected lead. In Norfolk nearly all of it is galvanized. A city with more lead pipe may see different results.

## Try it

You need Python 3.10 or newer.

```bash
cd firstdig
python3 examples/norfolk.py        # downloads the city's data, without addresses

# 1. Test the idea on past digs
python3 -m firstdig replay norfolk.csv --years built,installed --kinds building,ward --since 2026-01

# 2. Plan the next 500
python3 -m firstdig plan norfolk.csv --years built,installed --kinds building,ward \
    --digs 500 --group ward --map map.svg
```

The plan is a CSV that a crew can work down, with a reason on every row:

| order | id | chance | why | digs_nearby |
|---|---|---|---|---|
| 1 | SL055978 | 0.696 | results of nearby digs; built 1940-1944 | 46 |
| 2 | SL057817 | 0.695 | results of nearby digs; built 1940-1944 | 36 |
| 6 | SL062746 | 0.072 | random check | 45 |

The map averages estimates over 400 m squares, so it can be shared without singling out a home:

<img src="docs/map.svg" width="520" alt="Map of Norfolk in 400 metre squares, shaded by the average chance that an unknown line needs replacing.">

## How it works

```mermaid
flowchart LR
    A[Inventory CSV] --> B[Clues<br/>age, building, area]
    B --> C[Model<br/>one weight per clue]
    C --> D{replay<br/>did it beat<br/>past choices?}
    D -->|yes| E[plan]
    E --> F[90% likeliest lines]
    E --> G[10% random checks]
    F --> H[Dig]
    G --> H
    H -->|results| A
```

1. **Clues.** Years become five-year bands. Locations become map squares of 2 km, 500 m and 125 m, so the model can learn about a district and a street at once. A missing value is its own clue and is never filled in.
2. **Model.** Logistic regression with one weight per clue. Clues seen in only a few digs are held close to zero. Every estimate can be traced to the clues behind it.
3. **Replay.** Tests the model on your own history, in date order, before you trust it with a crew.
4. **Plan.** Ranks the unknown lines and mixes in random checks.

## Use your own data

One row per service line. Only `id` and `status` are required.

| Column | Meaning |
|---|---|
| `id` | Unique name for the line |
| `status` | `lead`, `galvanized` (requiring replacement), `non-lead` or `unknown` |
| `verified_on` | Date of the dig, `YYYY-MM-DD`. Needed for `replay` |
| `lat`, `lon` | Location. Strongly recommended |
| anything else | Used only if you name it in `--years` or `--kinds` |

Two traps, both present in the Norfolk data and handled in [`examples/norfolk.py`](examples/norfolk.py):

- **Guesses that look like facts.** Many "Non-Lead" labels come from an earlier model or from records. Give a line a known status only if someone saw the pipe.
- **Replaced pipes.** After a replacement, the record says "Non-Lead" and the original finding is gone. Leave those rows out, or keep the original result.

## Safeguards

- **A low score is never an all-clear.** In the 2026 replay, 143 of the 643 bad pipes had been scored under 10%. firstdig sets the order of digs. It does not label any line safe, and residents on unknown lines should still be told so.
- **Random checks are on by default.** Digging only where the model points would hide its mistakes. One dig in ten is drawn at random from all unknown lines, which also gives an unbiased view of what is left.
- **Neighbourhoods are compared.** `--group ward` shows each area's share of expected bad pipe beside its share of digs. In Norfolk's 500-dig plan, Ward 2 has 31% of the expected bad pipe but gets 19% of the digs. That is a choice for people to make, so the tool shows the gap and does not hide it.
- **Thin evidence is flagged.** The plan counts unknown lines with no verified dig nearby.
- **You choose the clues.** No column is used unless you name it. Leave out race, income and anything that stands in for them.

## Limits

- The replay can only rank lines Norfolk chose to dig. Lines nobody has dug may differ, so expect a different hit rate on them. The random checks will show you by how much.
- It uses today's copy of the inventory, so any clue corrected after a dig is seen in its corrected form.
- 147 dug lines were left out because they had since been replaced. Real hit rates were probably a little higher.
- I set the age bands and map squares using 2025 digs, then ran the 2026 test. Norfolk's data changes often, so your numbers will drift from these (downloaded 22 December 2026).
- [EPA encourages predictive modelling](https://www.epa.gov/system/files/documents/2026-08/508_0813inventorytips_clean.pdf) for inventories, using techniques your state agency has approved. Get that approval before using estimates for compliance.

## Codebase

```
firstdig/
├── firstdig/
│   ├── lines.py       read the CSV, turn columns into clues
│   ├── model.py       the logistic regression, and its reasons
│   ├── replay.py      month-by-month test on past digs
│   ├── plan.py        dig list, random checks, area comparison
│   ├── charts.py      the two SVG charts
│   └── __main__.py    command line
├── examples/
│   └── norfolk.py     download and clean a real city's inventory
├── tests/
│   └── test_firstdig.py
├── docs/              charts used on this page
└── pyproject.toml
```

`lines.py` feeds `model.py`. `replay.py` and `plan.py` both use the model and know nothing of each other. Run the tests, which work offline, with `python3 -m unittest discover tests`.
