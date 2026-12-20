<div align="center">

# ⚖️ FairGauge

**A bias audit you can run in one command.**
Check whether an automated hiring, lending or admissions system treats groups of people unequally.
No dependencies, no cloud, no data leaves your machine.

`Python 3.9+` · `stdlib only` · `~550 lines` · `MIT`

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report_dark.png">
  <img alt="FairGauge HTML report: a red 'Adverse impact found' verdict above a bar chart of impact ratios" src="docs/report_light.png">
</picture>

---

## Why this exists

Algorithms now screen résumés, score loan applications and rank tenants. When they pick up
bias, often through a stand-in feature like a career gap or a zip code, thousands of people
are affected before anyone notices.

Regulators have started to require audits:

| Rule | What it asks for |
|:--|:--|
| **EEOC Uniform Guidelines**, [29 CFR 1607.4(D)](https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XIV/part-1607/section-1607.4) | The *four-fifths rule*: a group selected at **under 80%** of the top group's rate is evidence of adverse impact. |
| **NYC Local Law 144** (in force since 2023) | Employers using automated hiring tools must publish a yearly **bias audit** with selection rates and impact ratios by sex, race/ethnicity *and their intersections*. |
| **EU AI Act**, Colorado AI Act, and others | Treat AI used in hiring or credit as *high-risk*, which means ongoing bias monitoring. |

Formal audits cost thousands of dollars and happen once a year. Fairness toolkits exist, but most
of them expect data scientists, notebooks and a large dependency stack. **FairGauge sits in the
gap.** HR teams, small startups, journalists, researchers and CI pipelines can use it to check a
decisions file in seconds, and between audits, not only once a year.

## What it does

```mermaid
flowchart LR
    A[decisions.csv<br/>one row per person] --> B[load<br/>yes/no or score → selected]
    B --> C[group<br/>each attribute + intersections]
    C --> D[measure<br/>rate · 95% CI · impact ratio · p-value]
    D --> E{status}
    E -->|ratio ≥ 0.8| OK[ok]
    E -->|ratio < 0.8, p < 0.05| AD[adverse]
    E -->|ratio < 0.8, noisy| W[watch]
    E -->|share < 2%| X[too small]
    D --> R[reports<br/>terminal · Markdown · JSON · HTML · SVG]
```

For every demographic column you name, and for **their intersection** (for example `sex × race`), FairGauge reports:

- **Selection rate** with a 95% Wilson confidence interval
- **Impact ratio**: the group's rate divided by the highest group's rate
- **p-value** from a two-proportion z-test against that top group, which separates real gaps from noise
- **TPR / FPR** (optional): if you have ground truth, were qualified people in each group selected at similar rates?
- A **plain-language verdict** that someone without a statistics background can act on

## Quick start

```bash
git clone <this repo> && cd EthicalAI/fairgauge

# Audit the bundled synthetic hiring data (2,000 invented applicants)
python -m fairgauge examples/hiring.csv --by sex race --outcome advanced \
       --label qualified --html report.html
```

```text
FairGauge audit · 2,000 decisions · overall selection rate 29.2% · 8 adverse · 0 watch

Verdict: ADVERSE IMPACT FOUND
  At least one group is selected at less than 80% of the rate of the most-selected group,
  and the gap is unlikely to be chance (p < 0.05). Investigate before relying on this system
  for decisions about people.

sex  (unknown/blank: 30)
  Group        n  Selected   Rate   95% CI  Impact ratio      p    TPR    FPR     Status
  Male       977       313  32.0%  29%–35%          1.00      —  66.5%   9.6%  reference
  Female     961       254  26.4%  24%–29%          0.83  0.007  58.4%   4.7%         ok
  Nonbinary   32         9  28.1%  16%–45%          0.88  0.640  54.5%  14.3%  too small

race  (unknown/blank: 66)
  Group       n  Selected   Rate   95% CI  Impact ratio       p    TPR    FPR     Status
  Asian     315       116  36.8%  32%–42%          1.00       —  75.2%  10.2%  reference
  White     855       283  33.1%  30%–36%          0.90   0.233  68.3%   9.4%         ok
  Black     331        75  22.7%  18%–27%          0.62  <0.001  59.5%   2.8%  ▲ adverse
  Hispanic  433        92  21.2%  18%–25%          0.58  <0.001  44.5%   4.4%  ▲ adverse
  ...
```

Optionally install it as a command with `pip install .`, then run `fairgauge ...`.

### Why intersections matter

In the sample data, women **pass** the four-fifths test on their own (0.83). Split by sex *and*
race, every group of women falls below the line:

<p align="center"><img src="docs/impact_ratios.svg" alt="Impact ratio bar chart for sex, race and sex × race, with a dashed line at 0.80" width="760"></p>

A single-axis audit would report this tool as fine for women. Kimberlé Crenshaw named this
blind spot *intersectionality*, and NYC LL144 requires intersectional tables for this reason.
FairGauge computes them by default.

## Usage

```text
fairgauge CSV --by COL [COL ...] (--outcome COL | --score COL) [options]
```

| Option | Meaning |
|:--|:--|
| `--by sex race` | Demographic columns to audit. Blank cells count as *unknown*: they are reported, but not compared. |
| `--outcome COL` | Yes/no column (`yes/no`, `1/0`, `true/false`, `hired`, `rejected`…). |
| `--score COL` | Numeric column. Selected means scoring above the **median** (LL144's "scoring rate"), or above `--cutoff X`. |
| `--label COL` | Optional yes/no ground truth. Adds TPR/FPR columns (equal opportunity). |
| `--threshold 0.8` | Impact-ratio line. |
| `--alpha 0.05` | Significance level for separating *adverse* from *watch*. |
| `--min-share 0.02` | Groups under 2% of the data are shown but not judged (as LL144 allows). |
| `--no-intersections` | Audit each column on its own only. |
| `--format text\|md\|json` | What to print to stdout. |
| `--html FILE` / `--svg FILE` | Also write a standalone report or chart. |
| `--fail-on adverse\|watch` | Exit `1` when the verdict is at least this bad. |

**Exit codes:** `0` passed (or no gate set) · `1` failed the `--fail-on` gate · `2` input error.

### Treat fairness like a failing test

Add the audit to CI, so a model retrain that introduces bias fails the build the same way a broken test does:

```yaml
# .github/workflows/fairness.yml
- name: Bias audit on validation-set decisions
  run: |
    python -m fairgauge out/val_decisions.csv --by sex race --score model_score \
           --fail-on adverse --format md >> "$GITHUB_STEP_SUMMARY"
```

## How to read the statuses

| Status | Meaning | What to do |
|:--|:--|:--|
| 🟢 `reference` | The group with the highest selection rate. All others are compared to it. | — |
| 🔵 `ok` | Impact ratio ≥ 0.80. | Keep monitoring. |
| 🟡 `watch` | Below 0.80, but the gap could be chance with this many people. | Gather more data, or review these decisions by hand. |
| 🔴 `adverse` | Below 0.80 **and** p < 0.05. | Investigate features and proxies. Don't deploy as-is. |
| ⚪ `too small` | Less than 2% of the data. Too few people to judge. | Report it anyway. Small groups are often the most at risk. |

## Codebase structure

```text
fairgauge/
├── fairgauge/            the package: stdlib only, each file has one job
│   ├── __init__.py       version string
│   ├── __main__.py       enables `python -m fairgauge`
│   ├── cli.py            argument parsing, output files, exit codes
│   ├── data.py           CSV → Record(groups, selected, label); yes/no and score parsing
│   ├── stats.py          Wilson interval, two-proportion z-test (about 30 lines, pure math)
│   ├── metrics.py        the audit: groups, rates, impact ratios, statuses, verdict
│   ├── report.py         renderers: text, Markdown, JSON, standalone HTML
│   └── svg.py            impact-ratio bar chart (light/dark aware, no plotting library)
├── examples/
│   ├── make_sample.py    seeded generator for a deliberately biased synthetic dataset
│   └── hiring.csv        its output: 2,000 invented applicants
├── tests/
│   └── test_fairgauge.py 15 unit tests: stats, rules, edge cases, CLI, sample regression
├── docs/                 generated sample outputs (report.html / .md / chart .svg / screenshots)
└── pyproject.toml        optional `pip install .`, adds the `fairgauge` command
```

Data flows in one direction: **`data` → `metrics` → `report`/`svg`**, and `cli` connects them.
Every stage uses plain dataclasses (`Dataset`, `Audit`, `Dimension`, `GroupStat`), so you can also use it as a library:

```python
from fairgauge import data, metrics, report

audit = metrics.run(data.load("decisions.csv", ["sex", "race"], outcome="hired"))
print(audit.verdict)                      # "ok" | "watch" | "adverse"
open("audit.html", "w").write(report.html(audit))
```

## Development

```bash
python -m unittest discover -s tests          # 15 tests, < 0.1 s
python examples/make_sample.py > examples/hiring.csv   # regenerate the sample (seeded)
```

## Design principles

- **Private by default.** The tool runs offline on your own machine, and nothing is uploaded. Demographic data is sensitive, and the audit shouldn't create a new risk.
- **Readable over clever.** About 550 lines with no dependencies, so an auditor, a lawyer or a skeptical engineer can read all of it in an afternoon.
- **Honest about uncertainty.** Confidence intervals, p-values and a separate *watch* status, so small samples don't produce false alarms or false reassurance.
- **Explains its results.** Every verdict comes with a sentence a non-statistician can act on.

## Limitations

FairGauge is a **screening tool, not a legal opinion.**

- The four-fifths rule is a rule of thumb. Passing it does not prove a system is fair, and failing it does not prove intent.
- It measures **outcomes**, not causes. Finding *why* (which feature or proxy) requires looking at the model.
- It can only audit the groups recorded in your data. People with missing demographics are counted, but not compared.
- Where the law requires an independent auditor (e.g. NYC LL144), use FairGauge to prepare and to monitor between audits, not as a substitute.

<sub>The sample dataset is fully synthetic. No real person's data is included.</sub>
