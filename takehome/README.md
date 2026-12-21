# takehome

**See what gig work really pays, on your own device.**

`takehome` reads the trip history a ride-hail or delivery worker can export from their app (or request under data-access laws) and answers four questions that platforms make hard to answer:

1. **After vehicle costs, what did I earn per hour, counting the waiting?**
2. **How much of my working time was unpaid?**
3. **Is the same work paying less than it used to?**
4. **Can my pay even be explained by the distance and time I worked?**

It's pure Python with **zero dependencies**, about 700 lines. It runs offline and never uploads anything.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img src="docs/report.png" alt="A takehome HTML report. Stat cards show $14.24 net per hour, 9 of 12 weeks below minimum wage, 37% of working time unpaid, same-work pay falling 6.1% every 4 weeks, and a 35% platform cut. Below are a bar chart of weekly net hourly pay against a dashed minimum-wage line, a line chart of the same-work pay index falling from 100 to 87, and a week-by-week table." width="720">
</picture>

<sub>Report for the bundled synthetic dataset (<code>examples/trips.csv</code>). Open <a href="examples/report.html"><code>examples/report.html</code></a> to see the full page.</sub>

---

## Why this matters

Millions of people work for apps that set pay with algorithms nobody outside the company can inspect. Researchers call the result **algorithmic wage discrimination**: two workers doing the same job get different pay, rates drift down without notice, and the hours spent waiting for the next job go unpaid.

The headline figure platforms publish is usually *pay per engaged hour, before expenses*. That leaves out:

| Left out of the headline | What `takehome` does instead |
|---|---|
| Unpaid time waiting between jobs | Counts it as working time (gaps inside a session) |
| Fuel, wear, insurance, depreciation | Subtracts a per-mile cost (default: IRS 2025 rate, $0.70) |
| Quiet rate cuts hidden by changing trip mix | Fits the pay rule, then tracks pay *for the same work* |
| How much of each fare the platform keeps | Computes the take rate wherever the customer price is known |

One worker's spreadsheet is anecdotal. The aggregate summaries from a hundred workers are evidence. `takehome pool` lets an organizer, a legal clinic or a researcher combine them **without ever collecting anyone's trip or location history**.

## Quick start

```bash
cd takehome
python -m takehome sample my-trips.csv                     # or use your own export
python -m takehome analyze my-trips.csv --min-wage 15 --html report.html --json summary.json
```

```text
TAKEHOME — what you really earned

  • After $0.70/mile in vehicle costs you earned $14.24/hour across 287 working hours (gross $21.08/hour).
  • 9 of 12 weeks paid less than the $15.00 minimum wage after expenses (lowest: 2026-W45 at $12.09/hour).
  • 37% of your working time (107 hours) was unpaid time waiting between jobs.
  • Pay for the same work fell about 6.1% every 4 weeks (last week's index: 87 vs. 100 in week one), after accounting for trip length.
  • On trips where the customer's price is known, the platform kept 35% of it.

Week       Trips  Hours     Net $  Net $/h  Waiting  Index
2026-W37      53   23.7    373.35    15.73      41%    100
2026-W38      53   22.2    385.46    17.38      30%     98
2026-W39      51   22.3    325.93    14.63      43%     96  ← below minimum
...
```

You can also install it with `pip install .`, which adds a `takehome` command. It needs Python 3.9 or newer.

### Your data

Use a CSV with one row per trip or delivery. Column names are case-insensitive, and `$1,234.50`-style money values are accepted.

| Column | Required | Meaning |
|---|---|---|
| `start`, `end` | yes | ISO date-times, such as `2026-09-07T16:08` |
| `pay` | yes | What the platform paid you, **excluding tips** |
| `tips` | | Tips for this trip |
| `miles` | | Paid distance (sets vehicle costs) |
| `fare` | | What the customer was charged (enables take rate) |

Most platforms offer a trip export in the app or on their driver website. In the UK and EU, GDPR Article 15 also gives you the right to request your full data.

### Options

| Flag | Default | |
|---|---|---|
| `--min-wage` | `15.00` | Your local hourly minimum wage |
| `--cost-per-mile` | `0.70` | Full vehicle cost per mile. Use `0` to see gross figures |
| `--gap` | `45` | A gap longer than this many minutes ends a working session |
| `--html` / `--json` | | Write the visual report or the shareable summary |

## Organizing: pool summaries, not trips

```bash
python -m takehome pool alice.json bo.json chen.json dee.json eli.json
```

```text
5 workers · 1,383.6 working hours
Median net pay: $14.29/hour after vehicle costs
5 of 5 had at least one week below minimum wage
Median unpaid waiting: 39% of working time
Median change in same-work pay: -6.2% per 4 weeks (5 workers saw pay fall)
Median platform take rate: 35%
```

The JSON summary holds only weekly totals ([example](examples/summary.json)). It has no timestamps, locations or individual trips. A test makes sure it stays that way.

## How it works

```mermaid
flowchart LR
    A[trips.csv] -->|trips.load| B[Trips]
    B -->|trips.sessionize| C[Sessions<br/>engaged + waiting time]
    B -->|analysis.fit_pay| D[Pay rule<br/>base + per mile + per minute]
    C --> E[Weekly periods]
    D --> F[Same-work index]
    E --> G{analysis.audit}
    F --> G
    G --> H[report.text]
    G --> I[report.html]
    G --> J[report.to_json] -->|pool.pool| K[Collective summary]
```

**Sessions and waiting time.** Trips are sorted and split wherever the gap exceeds `--gap`. Inside a session, *engaged time* is the union of trip intervals, so stacked deliveries are not double-counted. *Waiting time* is the rest of the session.

**Net hourly.** This is `(pay + tips − miles × cost_per_mile) ÷ (engaged + waiting hours)`, compared week by week against `--min-wage`.

**Same-work index.** A dip in weekly pay could just mean that week had shorter trips. To control for that, `takehome` fits one least-squares rule over all trips (`pay ≈ base + a·miles + b·minutes`). Each week it divides *actual pay* by *what the rule predicts for that week's exact trips*, then normalizes so week one is 100. A falling line means the same work is paying less. The trend is the least-squares slope, reported as % per 4 weeks.

**Explained pay (R²).** This is the share of pay variation that distance and time explain. If it falls below 60%, the report notes that pay is mostly set by factors the worker can't see.

**Take rate.** This is `1 − platform pay ÷ customer fare`, computed only on trips where the fare is known.

## Limitations, stated plainly

- **The estimates are conservative.** Waiting before the first job of a session, and miles driven between jobs, usually aren't in trip exports, so real hourly pay is likely *lower* than reported.
- The per-mile cost is a full-cost estimate (fuel, maintenance, insurance and depreciation). Workers who own an older car outright may have lower marginal costs, so set `--cost-per-mile` to match.
- The same-work index is a linear model. It is strong evidence of a trend, not proof of intent, and it can't see surge or bonus logic.
- This is not legal or tax advice. Minimum-wage rules for app-based workers vary by place, and many don't apply at all.

## Project structure

```text
takehome/
├── takehome/
│   ├── __init__.py     version
│   ├── __main__.py     `python -m takehome` entry point
│   ├── cli.py          argparse commands: analyze · pool · sample
│   ├── trips.py        CSV loading and validation, Trip/Session types, sessionize()
│   ├── analysis.py     Settings, Period totals, pay-rule fit, same-work index, findings
│   ├── report.py       terminal table, JSON summary, self-contained HTML with inline SVG charts
│   ├── pool.py         combine many workers' JSON summaries into collective medians
│   └── sample.py       synthetic trip generator with a planted pay cut (for demos/tests)
├── tests/
│   └── test_takehome.py   14 unittest cases: sessions, loading, maths, outputs, privacy
├── examples/
│   ├── trips.csv       12 weeks of synthetic trips (seed 7)
│   ├── report.html     the report shown above
│   └── summary.json    the shareable aggregate summary
├── docs/               README screenshots (light and dark)
└── pyproject.toml      packaging. No runtime dependencies
```

**Design choices.** The code uses only the standard library, so anyone can audit it and it installs anywhere. Each module has one job, and data flows one way (`trips → analysis → report`). The HTML report is a single file with no scripts and no network requests, adapts to light and dark mode, and is easy to email or print.

## Development

```bash
python -m unittest discover -s tests -t .   # 14 tests, < 0.1 s
python -m takehome sample examples/trips.csv && \
python -m takehome analyze examples/trips.csv --html examples/report.html --json examples/summary.json
```

All data in this repository is synthetic. No real worker's data was used.

## License

MIT
