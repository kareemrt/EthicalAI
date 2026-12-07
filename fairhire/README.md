<div align="center">

# ⚖️ fairhire

**Check hiring algorithms for bias using plain Python. No dependencies, no setup.**

Give it a CSV of who applied and who got through. It tells you whether any group is being screened out unfairly,
and whether that gap is real or just noise.

![python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![dependencies](https://img.shields.io/badge/dependencies-0-2e9e6b)
![tests](https://img.shields.io/badge/tests-13%20passing-2e9e6b)
![size](https://img.shields.io/badge/core-~550%20lines-5468d4)

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img alt="fairhire HTML report showing impact ratios by sex and race, with Female and Black applicants flagged for adverse impact" src="docs/report-light.png">
</picture>

---

## The problem

Most large employers now use software to screen résumés, rank candidates or score video interviews.
These tools learn from past hiring decisions, so they can pick up and scale old biases quietly. That is
what happened with a well-known résumé screener that learned to penalise the word *"women's"*.

Regulators have started to respond:

| Rule | What it asks for |
|---|---|
| **NYC Local Law 144** (in force since 2023) | An annual *independent bias audit* of any automated employment decision tool, reporting selection rates and **impact ratios** by sex, race/ethnicity and their **intersection**, with a public summary. |
| **EEOC Uniform Guidelines: "four-fifths rule"** | A group selected at less than **80%** of the top group's rate is evidence of adverse impact. |
| **EU AI Act** | Classes AI used in recruitment as **high-risk**, which brings bias-monitoring duties. |

Yet the tooling is mostly either expensive consultancies or heavy ML-fairness libraries that need a data-science stack.
Small employers, HR teams, journalists and the vendors themselves need something they can **run in a minute and read without a statistics degree**.

## What fairhire does

```mermaid
flowchart LR
    A[applicants.csv<br/><sub>one row per person</sub>] --> B[load<br/><sub>clean outcomes,<br/>normalise unknowns</sub>]
    B --> C[audit<br/><sub>rates · impact ratios ·<br/>Fisher exact test</sub>]
    C --> D{any group<br/>below ⅘ <i>and</i><br/>significant?}
    D -- yes --> E[✖ flag<br/>exit code 1]
    D -- no --> F[✓ pass<br/>exit code 0]
    C --> G[report<br/><sub>terminal · Markdown ·<br/>HTML · JSON · SVG</sub>]
```

- **Impact ratios as LL144 defines them.** It covers each demographic column plus the intersectional combination (e.g. *Female × Black*), and works for both **selection** (hired / advanced) and **scoring** tools (share scoring above the median).
- **Significance as well as ratios.** The four-fifths rule alone misfires both ways: it flags tiny groups by chance and misses real gaps in large ones. fairhire runs **Fisher's exact test** on every comparison, so each finding gets one of these labels:

  | | ratio ≥ 0.8 | ratio < 0.8 |
  |---|---|---|
  | **p ≥ 0.05** | ✓ ok | ▲ watch: gap, but too little data to be sure |
  | **p < 0.05** | ▲ watch: small but real gap | ✖ **adverse impact** |

- **Handles messy data.** It accepts `yes/no`, `1/0` or `selected/rejected` for outcomes. Blank, `Unknown` and `Prefer not to say` are counted as *unknown* and reported separately (LL144 asks for this). Categories under 2% of applicants are listed but excluded from the ratios.
- **Works as a CI gate.** The exit code is `1` when adverse impact is found, so a model retrain that introduces bias can **fail the build**.

## Quick start

```bash
cd fairhire
python -m fairhire examples/applicants.csv --outcome selected
```

```text
fairhire · 2,400 applicants · selection mode

race  (unknown: 101)
  ◆ Two or More Races                     27.2%  IR 1.00  p      —  ████████████████████
  ✓ Asian                                 24.9%  IR 0.91  p  0.698  ██████████████████
  ✓ White                                 23.5%  IR 0.87  p  0.399  █████████████████
  ▲ Hispanic or Latino                    20.5%  IR 0.75  p  0.144  ███████████████
  ✖ Black or African American              7.6%  IR 0.28  p <0.001  ██████
  · American Indian or Alaska Native      31.6%  IR    —  p      —
  · Native Hawaiian or Pacific Islander   13.8%  IR    —  p      —
```

The sample data comes from a synthetic screener with a **planted bias** against women and Black applicants.
fairhire flags both. It marks *Hispanic or Latino* as **watch** rather than a false alarm: the ratio is under 0.8, but the gap isn't statistically significant.

### More examples

```bash
# Shareable HTML report (self-contained, light/dark aware)
python -m fairhire examples/applicants.csv --outcome selected -f html -o report.html

# Score-based tool (LL144 "scoring rate": share above the median)
python -m fairhire examples/applicants.csv --score score

# Your own columns, stricter significance, save charts for a slide deck
python -m fairhire data.csv --outcome advanced --groups gender ethnicity --alpha 0.01 --svg-dir charts/

# Machine-readable output for dashboards
python -m fairhire data.csv --outcome hired -f json > audit.json
```

### Charts

`--svg-dir` writes one chart per dimension. Bars are coloured by status, and the dashed line marks the four-fifths threshold.

<img alt="Intersectional impact-ratio chart" src="docs/sex-race.svg" width="100%">

### Use as a CI fairness gate

```yaml
# .github/workflows/fairness.yml
- name: Bias audit of latest model predictions
  run: python -m fairhire predictions.csv --outcome advanced -f md -o audit.md
- uses: actions/upload-artifact@v4
  if: always()
  with: { name: bias-audit, path: audit.md }
```

### Use as a library

```python
from fairhire import load, run
from fairhire.report import to_markdown

audit = run(load("applicants.csv", groups=["sex", "race"], outcome="selected"))
for dimension, group in audit.flags:
    print(f"{dimension}: {group.category} impact ratio {group.impact_ratio:.2f}")
```

## Input format

One row per applicant. Column names are up to you; pass them with `--outcome`/`--score` and `--groups`.

| applicant_id | sex | race | score | selected |
|---|---|---|---|---|
| A00001 | Female | White | 78.4 | 1 |
| A00002 | Male | Asian | 64.0 | 0 |
| A00003 | Prefer not to say | Black or African American | 71.2 | 0 |

| Option | Default | Meaning |
|---|---|---|
| `--outcome COL` / `--score COL` | *(one required)* | binary decision, or numeric score |
| `--groups COL …` | `sex race` | demographic columns |
| `--no-intersectional` | off | skip the combined category |
| `--threshold` | `0.8` | impact-ratio cut-off |
| `--alpha` | `0.05` | significance level |
| `--min-share` | `0.02` | exclude categories smaller than this |
| `-f text\|md\|html\|json` | `text` | output format |
| `-o FILE` | stdout | write report to file (summary still shown) |
| `--svg-dir DIR` | — | save one SVG chart per dimension |

**Exit codes:** `0` no adverse impact · `1` adverse impact found · `2` input error.

## Codebase structure

```text
fairhire/
├── fairhire/                 the package (standard library only)
│   ├── __init__.py           public API: load, run, Settings, Audit
│   ├── __main__.py           CLI: argument parsing, output, exit codes
│   ├── data.py               CSV → typed Records: outcome parsing, unknowns, intersections, median cut-off
│   ├── audit.py              rates, impact ratios, reference group, exclusion, status classification
│   ├── stats.py              Fisher's exact test (log-space, exact at any sample size)
│   └── report.py             renderers: terminal, Markdown, JSON, SVG chart, HTML page
├── examples/
│   ├── generate_sample.py    reproducible synthetic data with a planted bias
│   ├── applicants.csv        2,400 sample applicants
│   ├── report.html           sample HTML output
│   └── report.md             sample Markdown output
├── tests/
│   └── test_fairhire.py      13 unit + end-to-end tests
└── docs/                     README images (generated by fairhire itself)
```

Data flows one way through three small layers, and each can be used on its own:

```mermaid
flowchart TB
    subgraph data.py
      L[load] --> DS[(Dataset<br/>records · dimensions · mode)]
    end
    subgraph audit.py
      DS --> R[run] --> AU[(Audit<br/>DimensionResult → GroupResult)]
      ST[stats.fisher_exact] -.-> R
    end
    subgraph report.py
      AU --> T[to_text] & M[to_markdown] & J[to_json] & H[to_html]
      H --> S[to_svg]
    end
```

**Design choices**

- **Zero dependencies.** An HR analyst, auditor or CI runner only needs Python 3.10+. Fisher's test is about 20 lines using `math.lgamma`, so there's no need for SciPy.
- **Immutable dataclasses** (`Dataset`, `Audit`, `GroupResult`) keep each stage pure and easy to test or serialise (`to_json` is just `asdict`).
- **Strict input checks with useful errors.** An unreadable outcome stops the run and names the line, because silently dropping rows would bias a bias audit.
- **Self-contained reports.** The HTML has inline CSS and inline SVG, with no CDN calls, so it can be emailed, archived or published as the LL144 summary.

## Running the tests

```bash
python -m unittest discover -s tests
```

The tests check Fisher p-values against SciPy reference values, the ratio and status logic, exclusion and unknown handling,
error messages, every renderer, the CLI exit codes, and that the planted bias in the sample data is found while unbiased groups are not.

## Limitations & responsible use

- fairhire is a **screening aid, not legal advice**. LL144 requires the audit to be done by an *independent* auditor; this tool makes their job, and your own monitoring, faster.
- Impact ratios measure **outcomes**, not intent or cause. A flag means "investigate", not "proven discrimination". A clean result does not mean a tool is fair in every sense (e.g. calibration or accessibility).
- Results are only as good as the demographic data. High *unknown* counts can hide disparities, so the report always shows them.
- Fisher's test is run per comparison without multiple-testing correction, which matches regulatory practice. With many intersectional groups, treat borderline p-values with care or lower `--alpha`.

## Roadmap ideas

- Disability and age (40+) dimensions with configurable reference groups
- Year-over-year comparison of two audits
- Confidence intervals on impact ratios
- Pre-filled LL144 public-summary template
