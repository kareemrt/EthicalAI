# Parity

**A zero-dependency bias audit for automated decisions.**
Point it at a CSV of hiring, lending, or screening outcomes. In about a second it tells you whether any
demographic group is being selected at a meaningfully lower rate, whether that gap is statistically
real, and whether the system's *mistakes* fall unevenly. It writes a report you can hand to a
compliance team, a regulator, or the people affected.

```bash
python -m parity applicants.csv --group sex --group race --outcome advanced --html report.html
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/summary-dark.png">
  <img alt="Parity HTML report: verdict banner and summary tiles" src="docs/summary-light.png">
</picture>

---

## Why this exists

Algorithms now screen résumés, rank job applicants, price loans, and triage benefit claims, often
before any human looks. When they learn from historical data, they can repeat historical
discrimination quietly and at scale.

Regulators are responding:

- **NYC Local Law 144** (in force since 2023) requires an independent **bias audit** before an
  employer uses an automated employment decision tool. The audit reports selection rates and
  impact ratios by sex, race/ethnicity, and their **intersection**.
- The **EU AI Act** classes hiring, credit scoring, and access to public services as *high-risk*,
  which brings bias-monitoring obligations.
- U.S. employment law has used the **four-fifths rule** since 1978: a group selected at less than
  80% of the top group's rate is evidence of adverse impact.

The math is simple, but in practice audits are expensive, done once a year, and hard to read. Many of
the teams that need one most (small employers, nonprofits, public agencies, journalists, advocacy
groups) have no data-science stack and no budget. **Parity makes a sound first-pass audit free,
repeatable, and readable**, so it can run on every model release and not only once a year.

## What it checks

| Check | Question it answers | How |
|---|---|---|
| **Selection rate** | How often is each group selected? | selected ÷ total, with a 95% Wilson confidence interval |
| **Impact ratio** | Is any group selected much less than the most-favoured one? | group rate ÷ highest rate; flagged below **0.80** |
| **Significance** | Could the gap be chance? | two-proportion z-test, or Fisher's exact test for small samples |
| **Intersectionality** | Are combinations hit hardest (for example older women)? | audits every pair of attributes, such as `sex × age_band` |
| **Error-rate parity** | Are *qualified* people missed more often in some groups? | true / false positive rate per group (needs a ground-truth label) |
| **Score audits** | What if the tool outputs a score, not a yes/no? | LL144-style "scoring rate": share scoring above the median |
| **Data gaps** | How many people didn't self-identify? | counts unknowns per attribute instead of silently dropping them |
| **Small-group guard** | Is this ratio based on six people? | groups under 2% of records are shown but not flagged |

## A worked example

[`examples/hiring.csv`](examples/hiring.csv) is a **synthetic** dataset of 3,000 applicants passing
through an automated résumé screener. No real people are in it. Its generator
([`make_hiring_data.py`](examples/make_hiring_data.py)) plants two biases: a strong one against
applicants aged 55+, and a subtle one against women.

```console
$ python -m parity examples/hiring.csv -g sex -g age_band -o advanced --depth 1
Parity bias audit  3,000 decisions · 1,008 selected (33.6%)

sex  (42 unknown)
  group           n    rate  impact ratio                     p  status
  Nonbinary      65   38.5%  ████████████████████ 1.00       —  reference
  Male        1,441   34.6%  ██████████████████·· 0.90   0.526  ok
  Female      1,452   31.8%  █████████████████··· 0.83   0.262  ok

age_band  (51 unknown)
  group       n    rate  impact ratio                     p  status
  18-34   1,223   36.5%  ████████████████████ 1.00       —  reference
  35-54   1,316   35.7%  ████████████████████ 0.98   0.693  ok
  55+       410   18.3%  ██████████······┊··· 0.50  <0.001* ADVERSE

Adverse impact detected for 1 group (1 statistically significant).
```

The age bias is obvious: older applicants are advanced at **half** the rate. The subtle sex penalty
does not cross the 0.80 line on its own (0.83). Add `--label qualified` and look at the
intersections, and the picture sharpens:

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/age-dark.png">
  <img alt="Age-band section of the report: 55+ flagged with impact ratio 0.50" src="docs/age-light.png">
</picture>

- **Qualified** applicants aged 55+ are advanced only **42%** of the time, against **69%** for those
  aged 18–34. The tool is not simply "stricter". It is missing good candidates.
- `sex × age_band` shows that **women aged 55+** fare worst of all (impact ratio **0.36**), a
  compounding effect that single-attribute audits miss.

Full outputs: [HTML report](docs/sample-report.html) · [Markdown report](docs/sample-report.md)

## Quick start

Requires Python 3.8+ and nothing else. Parity uses only the standard library.

```bash
git clone https://github.com/kareemrt/EthicalAI && cd EthicalAI/parity

python -m parity examples/hiring.csv -g sex -g race -g age_band -o advanced -l qualified \
       --html report.html --md report.md --json report.json

# optional: install the `parity` command
pip install .
```

### Your data

Use one row per decision. Column names are up to you:

```csv
applicant_id,sex,race,qualified,advanced
A00001,Female,Hispanic,yes,no
A00002,Male,White,no,yes
```

- Outcomes such as `1/0`, `yes/no`, `true/false`, `hired`, `approved` and `selected` are recognised
  automatically. Use `--positive VALUE` for anything else.
- Blank, `NA` and `unknown` count as "not disclosed" and are reported separately.

### Options

| Flag | Meaning | Default |
|---|---|---|
| `-g, --group COL` | demographic column to audit (repeatable) | *required* |
| `-o, --outcome COL` | yes/no decision column | one of `-o` / `-s` |
| `-s, --score COL` | numeric score; audits the rate of scoring above the median | |
| `-l, --label COL` | ground truth, enables TPR / FPR | |
| `--threshold` | impact-ratio cut-off | `0.8` |
| `--alpha` | significance level | `0.05` |
| `--min-share` | groups below this share aren't flagged | `0.02` |
| `--depth` | `1` = no intersections, `2` = pairs, `3` = triples… | `2` |
| `--html / --md / --json PATH` | write reports (`--json -` prints to stdout) | |
| `--strict` | exit `1` if anything is flagged | |
| `-q, --quiet` | no terminal summary | |

### Gate a model release in CI

```yaml
- name: Bias audit
  run: python -m parity predictions.csv -g sex -g race -o predicted_hire --strict --html audit.html
```

With `--strict`, a model that introduces adverse impact fails the build, the same way a failing
unit test does.

### Use it as a library

```python
from parity import load_csv, audit
from parity.report import to_dict

records, mode = load_csv("applicants.csv", ["sex", "race"], outcome="advanced")
report = audit(records, ["sex", "race"], mode=mode)

for attr, group in report.flagged:
    print(f"{attr}: {group.group} impact ratio {group.impact_ratio:.2f}")
```

## How it works

```mermaid
flowchart LR
    A[CSV of decisions] --> B[data.py<br/>parse · normalise outcomes<br/>score → above-median]
    B --> C[metrics.py<br/>bucket by group & intersections<br/>rates · impact ratios · TPR/FPR]
    S[stats.py<br/>Wilson CI · z-test · Fisher exact] --> C
    C --> D[report.py]
    D --> T[Terminal]
    D --> H[HTML<br/>self-contained, inline SVG]
    D --> M[Markdown]
    D --> J[JSON]
```

1. **Reference group.** This is the category with the highest selection rate, chosen only from groups
   large enough to trust. That matches the EEOC and LL144 convention.
2. **Impact ratio.** Each group's rate ÷ the reference rate. Below the threshold means *adverse*.
3. **Significance.** Each group is compared with the reference. Fisher's exact test is used whenever
   an expected cell count falls below 5, where the normal approximation stops being reliable.
4. **Status.** Every group gets one of four labels: `reference`, `ok`, `ADVERSE`, or `excluded`
   (too small to judge). A `*` marks statistical significance, which is reported separately from
   practical significance. A large gap in a small sample and a tiny gap in a huge sample are both
   worth knowing about, for different reasons.

## Codebase structure

```
parity/
├── parity/                 # the package: ~600 lines, standard library only
│   ├── __init__.py         # public API: audit(), load_csv(), result types
│   ├── __main__.py         # enables `python -m parity`
│   ├── cli.py              # argument parsing, wiring, exit codes
│   ├── data.py             # CSV → Record(groups, selected, label); outcome & score handling
│   ├── metrics.py          # the audit: grouping, intersections, ratios, error rates, status
│   ├── stats.py            # Wilson interval, two-proportion z-test, Fisher exact test
│   └── report.py           # renderers: terminal, Markdown, JSON, self-contained HTML
├── tests/
│   ├── test_stats.py       # statistics checked against published / SciPy reference values
│   └── test_audit.py       # four-fifths logic, small groups, unknowns, labels, CLI, example data
├── examples/
│   ├── make_hiring_data.py # reproducible synthetic dataset with planted biases
│   └── hiring.csv          # its output (3,000 rows)
├── docs/                   # sample reports and README screenshots
└── pyproject.toml          # optional install; exposes the `parity` command
```

Design choices:

- **No dependencies.** Compliance and HR machines are often locked down. `pip install pandas scipy`
  should not stand between someone and an audit.
- **Readable over clever.** Each module does one job and fits on a screen or two, so an auditor can
  read the code and check the method for themselves.
- **Reports are artifacts.** The HTML file is a single file with no network requests. It works offline,
  in dark mode, and on a phone, and it can be emailed or attached to a filing.

Run the tests:

```bash
python -m unittest discover -s tests -v
```

## Limits and responsible use

Parity measures **outcomes**. It is a smoke detector, not a verdict.

- **Passing is not proof of fairness.** A system can meet the four-fifths rule and still be unfair
  in other ways. It might rely on proxies such as zip code, or it might be accurate for one group and
  random for another.
- **Failing is not proof of discrimination.** It is a strong signal to investigate the features,
  the training data and the job requirements, together with legal counsel.
- **Labels can be biased too.** If "qualified" was itself decided by biased humans, error-rate
  metrics inherit that bias.
- **Collect demographic data carefully.** Use voluntary self-identification, store it apart from the
  decision pipeline, and use it only for auditing.
- **This is not legal advice.** Regulatory audits such as LL144 must be performed by an independent
  auditor. Parity helps you get ready for that audit and monitor between audits.

## License

MIT
