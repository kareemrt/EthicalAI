# fairaudit

**A zero-dependency bias audit for automated hiring, lending, and screening tools.**

Point it at a CSV of decisions. It tells you, in plain language and with the
statistics to back it up, whether any demographic group, or any *intersection*
of groups, is being selected at an unfairly low rate.

```
$ python -m fairaudit examples/hiring.csv --groups sex race --outcome advanced --label qualified

✗ FAIL: Adverse impact detected. At least one group is selected at a significantly lower rate.

■ race   (reference: Hispanic)
  group                            n     rate   ratio       p     TPR   status
  Asian                          309    28.8%    0.93   0.498   55.6%   ✓ PASS
  Black                          437    21.5%    0.69  <0.001   43.7%   ✗ FAIL
                                ↳ impact ratio 0.69 < 0.8
                                ↳ qualified candidates selected 18% less often
  ...
```

<p align="center">
  <img src="docs/report-screenshot.png" alt="HTML bias-audit report showing impact-ratio bars per group, with Female and Black candidates flagged red below the 0.8 threshold" width="720">
</p>

---

## Why this exists

Algorithms now make or shape decisions about who gets an interview, a loan,
an apartment, or a benefits review. When those systems learn from historical
data, they can quietly carry forward historical discrimination.

Regulators have started requiring audits:

| Jurisdiction | Rule | What it asks for |
|---|---|---|
| 🇺🇸 Federal (EEOC) | Uniform Guidelines, *four-fifths rule* | Selection rate of any group should be ≥ 80% of the highest group's rate |
| 🗽 New York City | Local Law 144 (2023) | Annual independent bias audit of automated employment decision tools, with impact ratios by sex, race/ethnicity, **and their intersections** |
| 🇪🇺 European Union | AI Act (high-risk systems: hiring, credit, education) | Bias monitoring, data governance, and documentation |
| 🏔️ Colorado | SB 24-205 (AI Act) | Impact assessments for high-risk AI used in consequential decisions |

Commercial audit platforms are expensive, and general-purpose ML fairness
libraries assume you have the model, a data-science team, and a heavy Python
stack. **Most organisations only have a spreadsheet of decisions.** That
includes small employers, nonprofits, HR teams, journalists, and advocates.

`fairaudit` is built for them. It runs anywhere Python runs, installs nothing,
reads a CSV, and produces a report a non-specialist can read and act on.

> ⚠️ `fairaudit` is a screening tool, not legal advice. A formal LL144 audit
> must be performed by an independent auditor. This tool helps you find
> problems early, monitor continuously, and know what to ask.

---

## What it measures

```mermaid
flowchart LR
    A[Decision log<br/>CSV] --> B{Outcome or<br/>score?}
    B -- yes/no column --> C[Selected]
    B -- numeric score --> D[Above median<br/>= selected]
    C --> E[Group by<br/>each attribute<br/>+ intersections]
    D --> E
    E --> F[Selection rate<br/>per group]
    F --> G[Impact ratio<br/>vs. most-selected]
    G --> H{< 0.8?}
    H -- no --> P[✓ PASS]
    H -- yes --> I{z-test<br/>p < 0.05?}
    I -- yes --> X[✗ FAIL]
    I -- no --> W[! REVIEW]
    E -. ground-truth labels .-> T[True-positive<br/>rate gap > 10%] --> W
```

| Metric | Meaning | Why it matters |
|---|---|---|
| **Selection rate** | Share of a group that the tool selected | The basic outcome each group experiences |
| **Impact ratio** | Group rate ÷ rate of the most-selected group | The legal standard (four-fifths rule, LL144) |
| **p-value** | Two-proportion z-test against the reference group | Separates real gaps from small-sample noise, so a FAIL is a real FAIL |
| **TPR** *(optional)* | Share of *qualified* people the tool selected | Equal opportunity: catches tools that pass the ratio test yet still overlook qualified people in a group |
| **FPR** *(optional)* | Share of *unqualified* people the tool selected | Shows whether some groups get more benefit of the doubt |

**Intersections matter.** A tool can look fair for women overall and for
Black candidates overall while being badly unfair to Black women. When you
pass two or more attributes, `fairaudit` audits every combination too. LL144
requires this.

**Small groups are reported, not hidden.** Categories under 2% of records
(configurable) are shown but not scored, because their ratios swing wildly
with a handful of people. LL144 allows the same exclusion.

### Status levels

| Status | Rule | What to do |
|---|---|---|
| ✓ **PASS** | Impact ratio ≥ threshold, no large TPR gap | Keep monitoring |
| ! **REVIEW** | Below threshold but not statistically significant, *or* qualified members of the group are selected >10 points less often | Gather more data, look closer |
| ✗ **FAIL** | Below threshold **and** significant (p < 0.05) | Treat as evidence of adverse impact. Investigate before further use |
| – **n/a** | Group under the minimum share | Reported for transparency, not scored |

---

## Quick start

Requires Python 3.10+. No packages to install.

```bash
git clone https://github.com/kareemrt/EthicalAI.git
cd EthicalAI/bias-audit

# Run on the included synthetic hiring data
python -m fairaudit examples/hiring.csv -g sex race -o advanced -l qualified \
    --out report.html report.md
```

Open `report.html` in any browser. It is a single self-contained file with no
external assets, and it supports light and dark mode.

Optionally install it as a command:

```bash
pip install .
fairaudit decisions.csv -g gender ethnicity -o hired
```

### Your own data

One row per person. You need at least one demographic column and either a
yes/no decision or a numeric score:

```csv
candidate_id,sex,race,qualified,score,advanced
C00000,Female,White,1,71.3,1
C00001,Male,Black,0,38.2,0
```

| Flag | Purpose |
|---|---|
| `-g, --groups COL [COL ...]` | Demographic columns to audit (required) |
| `-o, --outcome COL` | Yes/no decision. Accepts `1/0`, `true/false`, `yes/no`, `hired`, `approved`, … |
| `-s, --score COL` | Numeric score instead; "selected" means above the median (the LL144 *scoring rate*) |
| `-l, --label COL` | Optional ground truth (e.g. `qualified`, `repaid`) to enable TPR/FPR |
| `-t, --threshold X` | Minimum acceptable impact ratio (default `0.8`) |
| `--min-share X` | Exclude categories below this share of records (default `0.02`) |
| `--no-intersections` | Skip the combined-attribute audit |
| `--out FILE ...` | Write reports. Format from extension: `.html` `.md` `.json` `.txt` |
| `--strict` | Exit `1` on REVIEW as well as FAIL |

### Use it as a CI gate

The exit code is `1` when adverse impact is found, so you can block a model
release the same way you block failing tests:

```yaml
# .github/workflows/fairness.yml
- name: Bias audit
  run: |
    python -m fairaudit eval/decisions.csv -g sex race -o predicted -l actual \
      --out fairness-report.html --strict
- uses: actions/upload-artifact@v4
  if: always()
  with: { name: fairness-report, path: fairness-report.html }
```

### Use it as a library

```python
from fairaudit import load_csv, audit
from fairaudit.report import to_markdown

records = load_csv("decisions.csv", groups=["sex", "race"], outcome="hired")
results = audit(records, ["sex", "race"], threshold=0.8)

for a in results:
    print(a.attribute, a.status, [(g.group, round(g.impact_ratio or 0, 2)) for g in a.groups])
```

---

## The example dataset

`examples/hiring.csv` is **synthetic**. It simulates 3,000 applicants passing
through a resume screener. Every group is equally qualified (40% at random),
but the simulated screener has two injected biases: it advances qualified
women 15% less often and qualified Black candidates 35% less often.

A correct audit should flag exactly those groups and their intersections, and
nobody else. `fairaudit` does:

| Group | Impact ratio | p | Verdict |
|---|---|---|---|
| Female | 0.77 | <0.001 | ✗ FAIL |
| Black | 0.69 | <0.001 | ✗ FAIL |
| **Female · Black** | **0.52** | <0.001 | ✗ FAIL (the compound harm) |
| Asian, White, Hispanic, Male, Nonbinary | 0.92 – 1.00 | n.s. | ✓ PASS |

See the full output in [`docs/sample-report.md`](docs/sample-report.md) or open
[`docs/sample-report.html`](docs/sample-report.html). To regenerate the data
with different biases, edit `PENALTY` in [`examples/generate.py`](examples/generate.py).

---

## Codebase structure

```
bias-audit/
├── fairaudit/              the package, standard library only (~430 lines)
│   ├── __init__.py         public API: load_csv, audit, Audit, GroupResult
│   ├── __main__.py         enables `python -m fairaudit`
│   ├── cli.py              argument parsing, report writing, exit codes
│   ├── data.py             CSV → records; yes/no parsing; score → median cutoff
│   ├── metrics.py          selection rate, impact ratio, z-test, TPR/FPR, status rules
│   └── report.py           text / Markdown / JSON / HTML (inline SVG) renderers
├── examples/
│   ├── generate.py         seeded synthetic hiring data with known, injected bias
│   └── hiring.csv          3,000 generated rows
├── tests/
│   └── test_fairaudit.py   unit tests for every metric, plus end-to-end CLI tests
├── docs/
│   ├── report-screenshot.png
│   ├── sample-report.html  full HTML report for the example data
│   └── sample-report.md    same report as Markdown
├── pyproject.toml          optional `pip install .` → `fairaudit` command
└── README.md
```

### How the pieces fit

```mermaid
flowchart TB
    cli["cli.py<br/><i>parse flags, orchestrate</i>"]
    data["data.py<br/><i>load_csv()</i>"]
    metrics["metrics.py<br/><i>audit() → list[Audit]</i>"]
    report["report.py<br/><i>RENDERERS[fmt](audits)</i>"]
    out[("report.html · .md · .json · .txt<br/>+ exit code 0 / 1")]

    cli --> data -->|"records: {groups, selected, label}"| metrics
    metrics -->|"Audit(attribute, reference, groups[GroupResult])"| report --> out
    cli --> report
```

The modules depend on each other in one direction only. `metrics.py` never
reads files or prints, and `report.py` never computes statistics. Swapping the
input format or adding a renderer touches exactly one file.

**Key types** (`metrics.py`):

- `GroupResult`: one category's `n`, `selected`, `rate`, `impact_ratio`,
  `p_value`, `tpr`, `fpr`, `status`, and human-readable `notes`.
- `Audit`: one attribute (or intersection), its `reference` group, a list of
  `GroupResult`s, and a derived worst-case `status`.

---

## Testing

```bash
python -m unittest discover -s tests -v
```

The suite checks each metric against hand-computed cases: the four-fifths
boundary, small-sample downgrades from FAIL to REVIEW, minimum-share
exclusion, equal-opportunity gaps that pass the ratio test, and HTML escaping
of untrusted category names. It also checks end to end that the example data's
injected biases are found and that unbiased groups pass.

---

## Limitations and responsible use

- **Correlation, not cause.** A low impact ratio shows a disparity. It does
  not show why. Job-related, validated criteria can lawfully produce
  disparities, and the tool cannot judge that.
- **Labels can be biased too.** If "qualified" came from past human
  decisions, TPR/FPR inherit that bias. Use labels you trust.
- **Demographic data is sensitive.** Collect it voluntarily, store it
  separately, and delete it when the audit is done. `fairaudit` runs entirely
  locally and sends nothing anywhere.
- **Categories are yours to define.** The tool audits whatever groups appear
  in your data. Be thoughtful about who is missing or merged.
- **Multiple comparisons.** With many intersections, some low p-values will
  occur by chance. Treat isolated borderline FAILs among many groups with care.

---

## Roadmap

- [ ] Confidence intervals on impact ratios (Wilson / bootstrap)
- [ ] Fisher's exact test for very small groups
- [ ] Trend mode: compare audits over time from a folder of monthly logs
- [ ] Pre-filled LL144 summary table for public posting
