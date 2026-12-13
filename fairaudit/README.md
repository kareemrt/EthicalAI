<div align="center">

# ⚖️ fairaudit

**A transparent, dependency-free bias audit for automated decisions.**

Point it at a CSV of hiring, lending or admissions decisions. In under a second it tells you which
demographic groups are being selected at unfair rates, whether that gap is statistically real,
and how many people it cost.

`Python 3.9+` · `zero dependencies` · `~450 lines` · `MIT`

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img alt="fairaudit HTML report showing impact ratios for sex × race groups. Female × Black applicants advance at 0.22 the rate of Male × White applicants." src="docs/report-light.png">
</picture>

---

## Why this exists

Algorithms now screen a large share of job applications, loan requests and tenant checks. When
they are biased, they are biased **at scale and silently**: no one sees the thousands of
rejected applicants as a pattern.

Regulators have noticed:

| Rule | What it requires |
|---|---|
| **NYC Local Law 144** (2023) | An independent *bias audit* of every automated employment decision tool, with selection rates and impact ratios by sex, race/ethnicity and their **intersections**, published every year. |
| **EEOC Uniform Guidelines** (29 CFR 1607) | The **four-fifths rule**: a group selected at under 80% of the top group's rate is evidence of adverse impact. |
| **EU AI Act** (Annex III) | Hiring, credit and education systems are *high-risk* and need bias monitoring. |
| **Colorado AI Act** (SB 24-205) | Deployers of high-risk AI must take reasonable care to avoid algorithmic discrimination. |

Most of the tooling is in enterprise platforms or heavy ML libraries. Small employers, HR teams,
nonprofits, journalists and researchers need something they can **run, read and trust in five
minutes**. fairaudit is that tool.

## What it does

- **Selection-rate and impact-ratio tables**, the core metrics of LL144 and the EEOC guidelines.
- **Intersectional audits** (e.g. `sex × race`). These catch bias that single-axis checks miss
  (see [below](#the-intersectional-blind-spot)).
- **Practical and statistical significance together.** A gap is only flagged *adverse* when it is
  below 4/5ths **and** p < 0.05. Gaps that could be noise get a softer *review* flag instead of an alarm.
- **Shortfall**: the number of additional people from a group who would have needed to be selected
  to meet the 4/5ths line. It turns a ratio into a count of affected people.
- **Score mode**: for tools that output a score rather than a yes/no, it uses LL144's *scoring rate*
  (share of each group above the overall median).
- **Honest handling of missing data**: unknown demographics and groups under 2% of records are
  *reported* but never imputed or scored.
- **Four outputs**: a terminal table, Markdown, JSON (for pipelines) and a self-contained HTML report
  with light/dark themes and inline SVG charts.
- **CI gate**: `--fail` exits with code 2 when adverse impact is found, so a model retrain can't ship
  a regression unnoticed.

## Quick start

```bash
git clone https://github.com/kareemrt/EthicalAI && cd EthicalAI/fairaudit

# audit the bundled synthetic dataset — no install needed
python -m fairaudit examples/hiring_sample.csv --outcome advanced --by sex race -o report.html
```

```text
race  (n=2000, reference: White)
────────────────────────────────────────────────────────────────────────────────
Group               N  Selected   Rate  Impact       p  Shortfall  Status
Black             346        54  15.6%    0.41  <0.001         52  ✖ adverse
Hispanic          346       108  31.2%    0.82   0.022          —  ✔ ok
Asian             235        79  33.6%    0.88   0.205          —  ✔ ok
White            1033       393  38.0%    1.00       —          —  ★ reference
(unknown)          17         5  29.4%       —       —          —  · excluded
Native American    23        10  43.5%       —       —          —  · excluded

1 group(s) show adverse impact; 0 need review.
```

Read the **Black** row: applicants advanced at 41% of the White rate. That gap is far beyond chance
(p < 0.001), and **52 more Black applicants** would have needed to advance to meet the 4/5ths line.

Optionally install it as a command with `pip install .` and run `fairaudit …`.

### Usage

```text
fairaudit CSV (--outcome COL | --score COL) --by COL [COL ...] [options]

  --outcome COL        yes/no decision column (1/0, true/false, hired/rejected, …)
  --score COL          numeric score column; "selected" = above the median
  --by COL [COL ...]   protected attribute column(s); several → also audits the intersection
  --no-intersections   skip the combined audit
  --min-share F        exclude groups below this share of records (default 0.02)
  -o, --out FILE       write .md / .html / .json report (repeatable)
  --fail               exit code 2 if any group shows adverse impact
```

### Use it as a CI gate

```yaml
# .github/workflows/fairness.yml
- run: python -m fairaudit predictions.csv --outcome approved --by gender race --fail -o fairness.md
```

## The intersectional blind spot

The bundled dataset plants a modest penalty against women and against Hispanic and Black applicants.
Audit race alone and **Asian applicants look fine** (impact 0.88). Audit `sex × race` and
**Asian women fall to 0.71**, which is adverse and significant. White women (0.77) are also hidden by the
single-axis view.

```mermaid
flowchart LR
    A["race only<br/>Asian = 0.88 ✔"] -->|split by sex| B["Male × Asian = 0.84 ✔"]
    A -->|split by sex| C["Female × Asian = 0.71 ✖"]
    style C fill:#c8423b,color:#fff
    style B fill:#3f9e6e,color:#fff
    style A fill:#3f9e6e,color:#fff
```

This is why LL144 requires intersectional categories, and why fairaudit runs them by default.

## How it works

```mermaid
flowchart LR
    CSV[(decisions.csv)] --> D["data.py<br/>parse outcomes<br/>or median-split scores"]
    D --> M["metrics.py<br/>rates · impact ratios<br/>z-test · shortfall"]
    M --> R["report.py"]
    R --> T[terminal]
    R --> MD[Markdown]
    R --> J[JSON]
    R --> H["HTML + charts.py SVG"]
    M -.->|--fail| CI{{exit 2}}
```

For each attribute (and each intersection):

| Step | Formula |
|---|---|
| Selection rate | `selected / n` per group |
| Reference group | eligible group with the highest rate |
| Impact ratio | `rate / reference rate` |
| Significance | two-sided, pooled two-proportion z-test vs. reference |
| Shortfall | `ceil(0.8 × ref_rate × n) − selected` |
| Status | `ratio ≥ 0.8` → **ok** · `< 0.8 & p < .05` → **adverse** · `< 0.8 & p ≥ .05` → **review** |
| Excluded | `(unknown)` labels and groups `< 2%` of records |

All of it lives in [`fairaudit/metrics.py`](fairaudit/metrics.py), about 100 lines of plain Python that
an auditor or lawyer can read end to end.

## Codebase structure

```text
fairaudit/
├── fairaudit/               the package (stdlib only)
│   ├── __init__.py          public API: audit_attribute, median_split
│   ├── __main__.py          enables `python -m fairaudit`
│   ├── cli.py               argument parsing, orchestration, exit codes
│   ├── data.py              CSV loading, yes/no parsing, intersection labels
│   ├── metrics.py           ★ the math: rates, impact ratios, p-values, statuses
│   ├── report.py            text / Markdown / JSON / HTML renderers
│   └── charts.py            inline-SVG impact-ratio bar chart
├── examples/
│   ├── make_sample.py       seeded generator for a synthetic dataset with planted bias
│   └── hiring_sample.csv    2,000 synthetic applicants (no real people)
├── tests/
│   └── test_fairaudit.py    unit + CLI tests, incl. the EEOC textbook example
├── docs/
│   ├── sample-report.html   example HTML output
│   ├── sample-report.md     example Markdown output
│   └── report-*.png         README screenshots
└── pyproject.toml           optional `pip install .` → `fairaudit` command
```

**Design principles**

- **Readable over clever.** Every number in a report can be traced to a short, commented function.
- **Zero dependencies.** It installs anywhere Python runs, including locked-down HR laptops and air-gapped servers.
- **Data stays local.** No network calls and no telemetry. Sensitive demographic data never leaves the machine.
- **Pure core, thin shell.** `metrics.py` has no I/O, so you can use it as a library:

```python
from fairaudit import audit_attribute

audit = audit_attribute("gender", labels=["F", "M", "F", ...], outcomes=[True, False, ...])
for g in audit.flagged:
    print(g.group, round(g.impact_ratio, 2), g.status)
```

## Run the tests

```bash
python -m unittest discover -s tests
```

## Limitations and responsible use

- **This is a screening tool, not a legal opinion.** LL144 requires an *independent* auditor. fairaudit
  helps that person, and helps you find problems before they do.
- **The four-fifths rule is a rule of thumb.** Courts also weigh statistical and practical significance,
  job-relatedness and less-discriminatory alternatives.
- **Passing does not mean fair.** Equal selection rates say nothing about error rates, calibration or
  whether the features themselves encode historical bias. Use it as one lens among several.
- **The z-test assumes reasonably sized groups.** With small groups, treat *review* flags as prompts to
  gather more data, not as conclusions.
- **Collect demographic data ethically.** Use voluntary self-identification, store it separately from
  decision features, and never feed it back into the model.

## Roadmap

- [ ] Fisher's exact test for very small groups
- [ ] Year-over-year drift comparison between two audits
- [ ] Equalized-odds metrics when ground-truth labels are available

## License

MIT. Use it, fork it, and audit something that matters.
