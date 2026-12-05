<div align="center">

# ⚖️ Parity

**A zero-dependency bias audit for automated decisions.**

Point it at a CSV of decisions made by a hiring screen, credit model, tenant screen or admissions filter.
It tells you which demographic groups are selected less often, by how much, and whether the gap is real or noise.

`Python 3.10+` · `stdlib only` · `~500 lines` · `one command`

</div>

<p align="center">
  <img src="docs/charts/sex-race.svg" alt="Impact ratio by sex × race. Male × Asian 1.00, Male × Hispanic 0.93, Male × White 0.89 pass. Female × White 0.75, Female × Asian 0.71, Female × Hispanic 0.58, Male × Black 0.53 and Female × Black 0.46 fall below the 0.8 threshold." width="720">
</p>

---

## Why this exists

Algorithms now screen a large share of job applications, loan requests and rental applications. When they learn from
historical data, they can learn the history too: résumé gaps that penalise mothers, ZIP codes that stand in for race,
graduation years that stand in for age.

Regulators have started requiring people to check:

| Rule | What it requires |
|---|---|
| **EEOC four-fifths rule** (US, 29 CFR 1607.4D) | A group selected at **< 80%** of the top group's rate is evidence of adverse impact. |
| **NYC Local Law 144** (2023) | Annual independent **bias audits** of automated employment decision tools, with impact ratios per category **and per intersection** (sex × race), plus a *scoring rate* for tools that output scores. |
| **EU AI Act** (high-risk systems, Annex III) | Hiring, credit and education systems must be examined for possible biases and their data governance documented. |
| **Colorado AI Act** (SB 24-205) | Deployers of high-risk AI must take reasonable care to prevent algorithmic discrimination. |

The commercial tools for this are expensive, and the open-source ones mostly assume you're a data scientist with a
notebook, a model object and a dozen dependencies. Most people who need to run an audit, like a small HR team, a
compliance officer, a journalist with a FOIA'd spreadsheet or an engineer adding a CI check, just have **a table of
decisions**.

Parity takes that table and gives back an answer you can read and defend.

## What it does

```
$ parity examples/hiring.csv --outcome advanced --by sex race age_band

Parity bias audit  hiring.csv · 2,400 rows · outcome: advanced
selection rate · four-fifths threshold 0.8 · α = 0.05 (Fisher exact) · groups under 2% excluded

sex               n   share    rate  impact       p  status
Male          1,231   51.3%   33.9%   1.000       —  ◆ reference
Female        1,144   47.7%   25.9%   0.764  <0.001  ✗ adverse
Non-binary       25    1.0%   32.0%       —       —  · excluded (under 2% of sample)

race             n   share    rate  impact       p  status
Asian          292   12.2%   32.5%   1.000       —  ◆ reference
White        1,259   52.5%   32.2%   0.989   0.945  ✓ pass
Hispanic       417   17.4%   30.0%   0.921   0.509  ✓ pass
Black          361   15.0%   19.4%   0.596  <0.001  ✗ adverse
(unknown)       71    3.0%   36.6%       —       —  · excluded (category unknown)

age_band           n   share    rate  impact       p  status
Under 40       1,614   67.2%   35.1%   1.000       —  ◆ reference
40 and over      786   32.8%   19.7%   0.562  <0.001  ✗ adverse

3 groups show statistically significant adverse impact.
```

Add `--html report.html` and you get a self-contained report you can email to anyone, with light and dark themes and no
external assets:

<p align="center">
  <img src="docs/report-screenshot.png" alt="HTML report: a summary card saying 3 groups show statistically significant adverse impact, followed by an impact-ratio chart and a table for each attribute." width="640">
</p>

## How it decides

Each group gets one of five verdicts. The key idea is that **a low ratio alone isn't enough to call something bias, and
a small sample alone isn't enough to dismiss it.**

```mermaid
flowchart LR
    A[Group] --> B{Unknown, or<br/>under 2% of sample?}
    B -- yes --> X[· excluded<br/><sub>reported, not judged</sub>]
    B -- no --> C{Highest<br/>selection rate?}
    C -- yes --> R[◆ reference]
    C -- no --> D{Impact ratio<br/>≥ 0.8?}
    D -- yes --> P[✓ pass]
    D -- no --> E{Fisher exact<br/>p < 0.05?}
    E -- yes --> V[✗ adverse]
    E -- no --> Q[? review<br/><sub>gap may be noise:<br/>collect more data</sub>]
```

| Term | Meaning |
|---|---|
| **Selection rate** | Share of the group with a positive outcome (hired, approved, advanced). |
| **Scoring rate** | With `--score`: share of the group scoring above the whole sample's median (the NYC LL144 definition). |
| **Impact ratio** | Group's rate ÷ the reference group's rate. 1.0 is parity; below 0.8 fails the four-fifths rule. |
| **95% CI** | Wilson score interval on each rate, shown in the HTML and Markdown reports. |
| **p** | Two-sided Fisher exact test of the group against the reference. It's exact at any sample size, so small groups aren't misjudged by a normal approximation. |

## Quick start

No install needed. Clone and run:

```bash
cd parity
python examples/generate.py                       # writes examples/hiring.csv (synthetic, planted bias)
python -m parity examples/hiring.csv -o advanced -b sex race age_band
```

Or install the `parity` command:

```bash
pip install ./parity
parity your_data.csv --outcome hired --by gender ethnicity
```

### Your data

One row per person. You need one **outcome** column and one or more **demographic** columns. Other columns are ignored.

```csv
applicant_id,sex,race,age_band,score,advanced
A00001,Female,White,Under 40,70.4,yes
A00002,Male,Black,40 and over,58.1,no
```

* Outcomes can be `yes/no`, `1/0`, `true/false`, `hired`, `approved`, `rejected`, `denied` and similar. Unreadable rows are skipped and counted.
* Blank demographic values become `(unknown)`. They're reported, as LL144 requires, but kept out of the comparison.

### Recipes

```bash
# NYC LL144-style audit of a scoring tool, including intersections
parity applicants.csv --outcome score --score --by sex race --intersect --html audit.html

# Gate a model release in CI: exit code 1 if any group shows adverse impact
parity predictions.csv -o approved -b race sex --strict --quiet --json audit.json

# Markdown for a pull request or wiki, SVG charts for a slide deck
parity loans.csv -o approved -b race --md audit.md --svg charts/

# Stricter screening: flag anything under 0.9, at 99% confidence
parity data.csv -o hired -b sex --threshold 0.9 --alpha 0.01
```

<details>
<summary><b>All options</b></summary>

| Flag | Default | Description |
|---|---|---|
| `csv` | | Input file, one row per person |
| `-o, --outcome` | *required* | Decision column, or a numeric score with `--score` |
| `-b, --by` | *required* | One or more demographic columns |
| `-s, --score` | off | Treat outcome as a score and audit the rate of scoring above the median |
| `-x, --intersect` | off | Also audit every combination of the `--by` columns |
| `--threshold` | `0.8` | Impact-ratio threshold |
| `--alpha` | `0.05` | Significance level |
| `--min-share` | `0.02` | Exclude groups smaller than this share of the sample |
| `--html / --md / --json PATH` | | Write reports |
| `--svg DIR` | | Write one chart per attribute |
| `--strict` | off | Exit 1 when adverse impact is found |
| `-q, --quiet` | off | Suppress terminal output (respects `NO_COLOR` otherwise) |

Exit codes: `0` ok · `1` adverse impact found with `--strict` · `2` bad input.

</details>

### As a library

```python
from parity import load_csv, run
from parity.report import to_html

report = run(load_csv("hiring.csv"), outcome="advanced", attributes=["sex", "race"], intersect=True)

for attribute, group in report.adverse:
    print(f"{attribute}: {group.name} selected at {group.impact_ratio:.0%} of the top group's rate")

open("audit.html", "w").write(to_html(report))
```

## The example, and what it shows

`examples/generate.py` builds 2,400 synthetic applicants whose real qualifications come from **the same distribution
for everyone**. A simulated screening model then subtracts points for being female (−3), Black (−7), Hispanic (−2) or
40 and over (−6), and the top 30% advance.

Parity recovers three of the four planted biases on its own. The fourth is the point of the demo:

* **Hispanic applicants (−2 points) pass the four-fifths rule** (ratio 0.92, p = 0.51). The rule catches large gaps.
  Subtle bias can sit under the threshold, so a pass means "no evidence at this threshold", not "fair".
* **Intersections show more than single attributes.** With `--intersect`, *Female × Black* comes out at 0.46, worse
  than either attribute on its own (0.76 for sex, 0.60 for race). This is why LL144 requires intersectional reporting.
* **Small groups disappear from the comparison.** Non-binary applicants (1%) are excluded by the 2% rule LL144 allows.
  Parity still lists them, with rates and confidence intervals, so the exclusion is visible.

Reproduce: `python examples/generate.py && python -m parity examples/hiring.csv -o advanced -b sex race -x`.
Pre-built outputs: [`report.html`](examples/report.html) · [`report.md`](examples/report.md) · [`report.json`](examples/report.json).

## Codebase structure

```
parity/
├── parity/                  the package (stdlib only)
│   ├── __init__.py          public API: run, load_csv, audit_attribute, fisher_exact, wilson
│   ├── __main__.py          CLI: argument parsing, output files, exit codes
│   ├── audit.py             core logic: outcome parsing, rates, impact ratios, verdicts
│   ├── stats.py             Fisher exact test + Wilson interval (~40 lines)
│   └── report.py            renderers: terminal, Markdown, JSON, SVG chart, HTML page
├── examples/
│   ├── generate.py          synthetic hiring data with planted, documented bias
│   ├── hiring.csv           its output (seeded, reproducible)
│   └── report.{html,md,json}  sample audit outputs
├── tests/
│   └── test_parity.py       unit tests: stats vs. reference values, verdict logic, CLI
├── docs/
│   ├── charts/*.svg         charts generated by `parity --svg` (used in this README)
│   └── report-screenshot.png
└── pyproject.toml           packaging; installs the `parity` command
```

Data flows one way and each module has one job:

```mermaid
flowchart LR
    CSV[(CSV)] --> L[audit.load_csv]
    L --> R[audit.run]
    R -->|per attribute<br/>+ intersections| AA[audit.audit_attribute]
    AA --> S[stats.fisher_exact<br/>stats.wilson]
    AA --> REP[Report<br/><sub>dataclasses</sub>]
    REP --> T[to_text]
    REP --> M[to_markdown]
    REP --> J[to_json]
    REP --> H[to_html]
    H --> SVG[to_svg]
```

* **`audit.py`** has no I/O beyond `load_csv` and no formatting. It returns plain frozen dataclasses (`Report` → `Audit` → `Group`), so it's easy to test or embed in a pipeline.
* **`report.py`** only reads those dataclasses. Adding a format (PDF, Slack message) means adding one function.
* **`stats.py`** is self-contained. The Fisher test works in log space with `math.lgamma`, so it stays stable for tables with tens of thousands of rows.

## Tests

```bash
cd parity && python -m unittest discover tests -v
```

The statistics are checked against SciPy reference values. The verdict logic is tested on hand-built tables (clear
bias, a small-sample gap, a pass, unknown and tiny groups), along with score mode, intersections, every renderer and the
CLI exit codes.

## Limits: please read before relying on results

Parity measures **outcome disparities**. That's a necessary check and not a complete one.

* **It isn't a legal opinion.** Adverse impact is evidence that calls for investigation and justification. It doesn't prove discrimination, and passing doesn't prove there's none. An LL144 audit must be done by an *independent* auditor; Parity can be their tool, not a replacement for them.
* **The four-fifths rule is a blunt instrument.** It misses small gaps (see the Hispanic example) and can be unstable for small groups. Read the ratio, the p-value and the confidence interval together.
* **Selection rates ignore qualification.** Equal rates can still hide unequal error rates, such as qualified people in one group being rejected more often. If you have ground-truth labels, audit error rates as well.
* **You need demographic data to audit for bias.** Collect it lawfully, with consent, store it separately, and use it only for auditing.
* **Self-reported categories are coarse.** Binary sex fields, "Two or more races" and missing data all hide people. Parity reports excluded and unknown groups so that gap stays visible.

## License

MIT. Use it, fork it, put it in your pipeline.
