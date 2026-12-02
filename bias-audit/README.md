# ⚖️ fairaudit

**Check whether an automated decision system treats groups of people fairly. One CSV in, one clear report out.**

`fairaudit` audits the decisions made by résumé screeners, loan approval models, tenant screening, admissions filters,
or any other yes/no system that affects people. It reports **who gets selected less often**, whether the gap is
**statistically real or just noise**, and whether **qualified people are being wrongly rejected**.

No dependencies. Pure Python standard library. About 400 readable lines. Runs in milliseconds.

```bash
python -m fairaudit decisions.csv --groups sex,race --outcome hired
```

<p align="center">
  <img src="docs/impact_race.svg" alt="Impact ratio by race: Black applicants at 0.66, below the 0.8 four-fifths line" width="640">
</p>

---

## Why this exists

Automated tools now screen **most job applications** at large employers, and similar models decide credit limits,
rental applications and insurance prices. When these systems learn from historical data, they can quietly copy
historical discrimination. Often it comes in through *proxy* features like zip code, an employment gap or the
name of a college, and nobody ever types "race" or "sex" into the model.

Regulators have noticed:

| Regulation | What it requires |
|---|---|
| **NYC Local Law 144** (in force since 2023) | Annual independent *bias audit* of automated employment decision tools, published impact ratios by sex, race/ethnicity and their intersection |
| **EU AI Act** (high-risk obligations phasing in) | Hiring, credit and education systems are *high-risk*: bias monitoring and data governance are mandatory |
| **US EEOC Uniform Guidelines** (1978, still the benchmark) | The **four-fifths rule**: a selection rate under 80% of the top group's rate is evidence of adverse impact |
| **Colorado AI Act** | Deployers of high-risk AI must use reasonable care to prevent algorithmic discrimination |

Commercial audits cost thousands of dollars, and the open-source fairness toolkits pull in heavy ML stacks and expect
a data scientist to drive them. **Small employers, nonprofits, journalists, researchers and HR teams need something they
can just run and read.** `fairaudit` is that tool.

## What it measures

```mermaid
flowchart LR
    A[(decisions.csv)] --> B[data.py<br/>load + clean<br/>build intersections]
    B --> C[metrics.py<br/>selection rates<br/>impact ratios<br/>z-test · TPR/FPR]
    C --> D{report.py}
    D --> E[📝 Markdown]
    D --> F[🌐 HTML + SVG]
    D --> G[🧩 JSON]
    C --> H[exit code<br/>for CI gates]
```

| Metric | Question it answers | Source |
|---|---|---|
| **Selection rate** | What share of each group gets a "yes"? | LL144 |
| **Impact ratio** | Group rate ÷ the highest group's rate. Below **0.8** is a red flag | EEOC four-fifths rule, LL144 |
| **p-value** | Could the gap plausibly be random chance? (two-proportion z-test) | Standard statistics |
| **Scoring rate** | For numeric scores: share of each group scoring above the median | LL144 |
| **Intersectional groups** | Is the system unfair to e.g. *Black women* even if it looks fine on sex and race separately? | LL144, Crenshaw |
| **TPR / FPR** *(optional)* | Among people who were actually qualified, who got rejected? | Equal opportunity (Hardt et al., 2016) |

Every group gets a plain-language **status**:

| Status | Meaning |
|---|---|
| ✅ **ok** | Impact ratio ≥ 0.8 |
| ⚠️ **watch** | Below 0.8, but the group is too small (<2% of data, or undisclosed) or the gap isn't statistically significant. Collect more data before drawing conclusions |
| 🚩 **adverse** | Below 0.8 **and** significant at p < 0.05. Investigate now |

> **Why not just the four-fifths rule?** On small samples it fires on pure noise, and on huge samples it misses gaps that
> are real. Pairing it with a significance test, as courts and the EEOC increasingly do, separates "suspicious" from
> "proven". Small groups are still reported but never used as the baseline, so one lucky 3-person group can't distort
> everyone else's ratio.

## Quick start

```bash
git clone <this repo> && cd EthicalAI/bias-audit

# Audit the bundled synthetic résumé-screening log
python -m fairaudit examples/hiring.csv -g sex,race -o advanced -l qualified

# Self-contained HTML report with charts
python -m fairaudit examples/hiring.csv -g sex,race -o advanced -f html --out report.html

# Audit a numeric score instead of a yes/no decision (LL144 "scoring rate")
python -m fairaudit examples/hiring.csv -g sex,race -s score

# Optional: install the `fairaudit` command
pip install .
```

Requires Python 3.9+. No packages to install.

### Your data

One row per decision. Any extra columns are ignored.

```csv
applicant_id,sex,race,advanced,qualified
A00001,Female,Black,0,1
A00002,Male,White,1,1
A00003,Female,,0,0          ← blank = "(unknown)", reported but never the baseline
```

* **Outcome** values like `1 / yes / true / hired / approved / selected` count as selected (case-insensitive).
* **Ground truth** (`--label`) is optional. When you have it (later job performance, actual loan repayment,
  a human expert review), it unlocks the qualified-but-rejected analysis.

### CLI reference

| Flag | Description |
|---|---|
| `csv` | Path to the decisions file |
| `-g, --groups` | Comma-separated protected attributes, e.g. `sex,race,age_band` |
| `-o, --outcome` | Yes/no column. *Or*: |
| `-s, --score` | Numeric column; "selected" means above the median |
| `-l, --label` | Optional ground-truth column, enables TPR/FPR and the equal-opportunity gap |
| `-f, --format` | `md` (default), `html`, `json`, `svg` |
| `--out` | Write to a file instead of stdout |
| `--no-intersect` | Skip intersectional (`sex × race`) groups |
| `--strict` | Exit with code **1** if any 🚩 adverse impact is found |

Exit codes: `0` success · `1` adverse impact (with `--strict`) · `2` bad input.

## Example: catching a biased screener

[`examples/make_sample.py`](examples/make_sample.py) simulates 2,400 applicants scored by a "model" that sees true
skill **plus a proxy feature that penalizes women and Black and Hispanic applicants**. Nobody told the model anyone's
race or sex. Here is what `fairaudit` finds ([full report](docs/sample_report.md) · [HTML version](docs/sample_report.html)):

<p align="center">
  <img src="docs/impact_sex.svg" alt="Impact ratio by sex: Female at 0.69, below the four-fifths line" width="640">
</p>

```
## sex
| Group     | N    | Rate  | Impact ratio |                        | p-value | Status     | TPR   |
|-----------|------|-------|--------------|------------------------|---------|------------|-------|
| Nonbinary | 39   | 33.3% | 1.08         | ████████████████████   | 0.739   | ✅ ok      | 84.6% |
| Male      | 1171 | 30.8% | 1.00         | ████████████████████   | ref     | ✅ ok      | 72.2% |
| Female    | 1190 | 21.2% | 0.69         | ██████████████░░░░░░   | <0.001  | 🚩 adverse | 53.1% |

Equal-opportunity gap (max − min TPR among qualified people): 19.2%
```

**How to read it:** women are advanced at 69% of the rate men are, and the gap is far too large to be chance.
Worse, the **TPR** column shows that among applicants who were *actually qualified*, 72% of men advanced but only
53% of women did. The model isn't rejecting women who would have failed anyway; it is rejecting qualified women.
The intersectional table goes further: **Hispanic and Black women** sit at impact ratios of **0.47 and 0.49**,
lower than either attribute shows on its own.

## Use it in CI

Put a fairness gate in front of model releases, the same way you gate on failing tests:

```yaml
# .github/workflows/fairness.yml
- name: Bias audit of the candidate model's decisions on the holdout set
  run: python -m fairaudit holdout_predictions.csv -g sex,race -o predicted --strict -f md --out audit.md
```

A model that introduces significant adverse impact fails the build, and `audit.md` explains why.

## Use it as a library

```python
from fairaudit import run

for a in run("decisions.csv", ["sex", "race"], outcome="approved"):
    for g in a.groups:
        print(a.attribute, g.name, round(g.impact_ratio, 2), g.status)
```

## Codebase structure

```
bias-audit/
├── fairaudit/               # the package (stdlib only)
│   ├── __init__.py          # public API: run(), audit(), load()
│   ├── __main__.py          # CLI: argument parsing, exit codes
│   ├── data.py              # CSV → Record list; outcome/score parsing; intersectional keys
│   ├── metrics.py           # GroupResult/Audit dataclasses; impact ratio, z-test, TPR/FPR, status rules
│   └── report.py            # renderers: Markdown, JSON, SVG chart, self-contained HTML
├── examples/
│   ├── make_sample.py       # reproducible synthetic hiring log with injected proxy bias
│   └── hiring.csv           # its output (2,400 rows, seed 42)
├── docs/
│   ├── sample_report.md     # generated Markdown report
│   ├── sample_report.html   # generated HTML report
│   └── impact_*.svg         # charts embedded in this README
├── tests/
│   └── test_fairaudit.py    # unit + end-to-end tests (python -m unittest discover -s tests)
└── pyproject.toml           # optional install; exposes the `fairaudit` command
```

**Design principles**

* **Readable over clever.** Each module has one job and the statistics fit on one screen. Anyone auditing the
  auditor can check the math in [`metrics.py`](fairaudit/metrics.py).
* **Zero dependencies.** Nothing to install, nothing to break, and it runs anywhere Python does, including
  air-gapped HR and compliance environments where sensitive data must stay put.
* **Data flows one way.** `data.load → metrics.audit → report.render`. Each stage is a pure function over plain
  dataclasses, so each is easy to test on its own.
* **Conservative by default.** Uncertain findings are labelled ⚠️ watch, not 🚩. Small and undisclosed groups are
  shown but never set the baseline.

### Key constants (`metrics.py`)

| Constant | Default | Meaning |
|---|---|---|
| `FOUR_FIFTHS` | `0.8` | Impact-ratio threshold |
| `ALPHA` | `0.05` | Significance level |
| `MIN_SHARE` | `0.02` | Groups below this share of the data can't be the reference (mirrors LL144's 2% exclusion) |

## Tests

```bash
python -m unittest discover -s tests
```

Covers the impact-ratio math, threshold boundaries, small-group handling, a p-value checked against a
hand-computed result, error rates, every renderer, CLI exit codes, input validation, and an end-to-end check that the
injected bias in the example data is detected.

## Limitations: please read

* **A screening aid, not a legal opinion.** A 🚩 flag means *investigate*, not *guilty*, and a clean report
  doesn't prove a system is fair. LL144 requires an *independent* auditor. This tool helps you prepare for one, or
  check their work.
* **Selection-rate parity is one definition of fairness among several**, and some definitions can't all be satisfied
  at once (Kleinberg et al., 2016; Chouldechova, 2017). That's why TPR/FPR are reported next to it. Pick the metric
  that matches the harm you care about.
* **Garbage in, garbage out.** Self-reported demographics are incomplete, and "ground truth" labels can carry
  historical bias of their own.
* **Many comparisons → some false alarms.** With many intersectional groups, expect roughly 1 in 20 to cross
  p < 0.05 by chance. Treat isolated intersectional flags as leads to follow up.
* **Handle demographic data with care.** Run audits where the data already lives, and don't commit real people's
  data to version control.

## Roadmap

- [ ] Age-band helper (ADEA 40+ comparisons)
- [ ] Bootstrap confidence intervals on impact ratios
- [ ] Trend mode: compare audits across months to catch drift
- [ ] Holm correction option for intersectional comparisons
- [ ] Mitigation hints: threshold sweep showing the accuracy/parity trade-off

## License

MIT. Use it, fork it, and audit something.
