<div align="center">

# ⚖️ equitas

**Is your algorithm treating people fairly? Check it in one command.**

A zero-dependency bias auditor for automated decisions in hiring, lending, housing and admissions.
Give it a CSV of decisions and you get a regulator-style adverse-impact report in seconds.

`Python 3.10+` · `stdlib only` · `~600 lines` · `MIT`

<img src="docs/img/impact-gender-race.svg" alt="Impact ratio chart by gender and race" width="720">

</div>

---

## The problem

Algorithms now screen résumés, score loan applicants, rank tenants and flag students. When those
systems learn from historical data they can **quietly reproduce discrimination** through proxies:
career gaps that stand in for gender, zip codes that stand in for race.

- **Regulators now require audits.** [NYC Local Law 144](https://www.nyc.gov/site/dca/about/automated-employment-decision-tools.page) (2023) requires an annual, published bias
  audit of any automated employment decision tool. The EU AI Act classes hiring and credit as
  *high-risk*, and Colorado, Illinois and California have followed with laws of their own.
- **The tools haven't kept up.** Enterprise fairness platforms cost money and come with a
  learning curve. Open-source toolkits pull in heavy ML stacks and report dozens of metrics
  without saying which ones regulators actually use.
- **The people who most need audits** (HR teams, small lenders, nonprofits, journalists,
  researchers) often have a spreadsheet and no data-science team.

## What equitas does

equitas answers the question regulators ask, *"Does this system select some groups at a
meaningfully lower rate than others?"*, and answers it in plain language.

| | |
|---|---|
| 📏 **Four-fifths rule** | Impact ratio for every group, the metric EEOC guidance and NYC LL144 use |
| 🧪 **Statistical significance** | Fisher exact or z-test, so random noise isn't reported as discrimination |
| 🔀 **Intersectional analysis** | Finds harm that only shows up in combinations such as *Black women* |
| 🎯 **Error-rate fairness** | With ground-truth labels: equal-opportunity (TPR) and FPR gaps |
| 🧯 **Honest about uncertainty** | Wilson confidence intervals; small and unknown groups flagged, never over-claimed |
| 📄 **Four outputs** | Terminal summary, standalone HTML, Markdown with SVG charts, and JSON |
| 🚦 **CI-ready** | Non-zero exit code on adverse impact, so a biased model can block a deploy |
| 🪶 **Zero dependencies** | Pure Python stdlib, so it runs on locked-down laptops and air-gapped servers |

## Quick start

```bash
cd equitas
python -m equitas examples/hiring.csv --outcome advanced --attrs gender,race --label qualified \
       --html report.html
```

```text
equitas · bias audit of hiring.csv
3,000 decisions · outcome: binary decision · overall selection rate 38.2%
❌  Adverse impact detected

▸ gender  (reference: Male)
  group                             n     rate   impact        p  status
  Male                          1,480    41.8%    1.000      ref  OK
  Female                        1,426    34.7%    0.830   <0.001  OK
  Non-binary                       94    34.0%    0.814    0.137  OK

▸ race  (reference: Asian)
  group                             n     rate   impact        p  status
  Asian                           279    44.1%    1.000      ref  OK
  White                         1,573    42.0%    0.952    0.507  OK
  (unknown)                        58    37.9%    0.860    0.389  OK  unknown category, small sample
  Hispanic                        574    32.1%    0.727   <0.001  FAIL
  Black                           516    30.4%    0.690   <0.001  FAIL

▸ gender × race  (reference: Male · Asian)
  ...
  Female · Black                  239    26.8%    0.559   <0.001  FAIL
```

Optionally install it as a command with `pip install -e .`, then run `equitas data.csv -o ... -a ...`.

### The demo's story: the intersectional blind spot

`examples/hiring.csv` is **fully synthetic**. A fake résumé screener scores 3,000 candidates whose
skill is drawn from *the same distribution for everyone*, then quietly penalises two proxies:
career gaps (more common for women) and "redlined" zip codes (more common for Black and Hispanic
applicants).

<table>
<tr>
<td width="50%"><img src="docs/img/impact-gender.svg" alt="Impact ratio by gender"></td>
<td width="50%"><img src="docs/img/impact-race.svg" alt="Impact ratio by race"></td>
</tr>
</table>

Look at **gender alone** and the screener *passes* the four-fifths rule (0.83). Look at
**gender × race** and Black women are selected at **0.56×** the rate of the top group, a
severe and statistically significant disparity that a single-attribute audit misses entirely.
This is the pattern [Gender Shades](http://gendershades.org/) documented in commercial face
recognition, and it is why equitas computes intersections by default.

Browse the full sample output in [`docs/sample-report.md`](docs/sample-report.md), or open
[`docs/sample-report.html`](docs/sample-report.html) locally.

<div align="center">
<img src="docs/img/report-preview.png" alt="HTML report preview" width="640">
</div>

## How it decides

```mermaid
flowchart LR
    A[CSV of decisions] --> B{Outcome column}
    B -->|yes/no, 0/1| C[Selected?]
    B -->|numeric + --threshold| C
    B -->|numeric only| D[Score > median<br/><i>LL144 scoring rate</i>] --> C
    C --> E[Group by each attribute<br/>+ every intersection]
    E --> F[Rate · Wilson CI · TPR/FPR]
    F --> G[Reference = highest-rate<br/>trusted group]
    G --> H[Impact ratio + p-value]
    H --> I{ratio < 0.80?}
    I -->|no| OK[✅ ok]
    I -->|yes, p < 0.05,<br/>trusted group| FAIL[❌ fail]
    I -->|yes, otherwise| WARN[⚠️ warn]
```

| Status | Meaning | What to do |
|:---:|---|---|
| ✅ `ok` | Impact ratio ≥ 0.80 | Keep monitoring |
| ⚠️ `warn` | Below 0.80, but not significant or based on a small or unknown group | Gather more data and investigate |
| ❌ `fail` | Below 0.80 **and** statistically significant in a well-sized group | Adverse impact: investigate features, retrain, or add human review |

A **trusted** group has at least 30 people (`--min-n`), makes up at least 2% of the data (the
LL144 exclusion threshold), and isn't a missing value. Untrusted groups are always *reported* but
can never become the reference or be escalated to `fail`. That protects against both
false alarms and cherry-picked baselines.

## Usage

```text
equitas CSV -o OUTCOME -a ATTR[,ATTR...] [options]

required
  -o, --outcome COL       decision column (0/1, yes/no, hired/rejected...) or a numeric score
  -a, --attrs COLS        comma-separated protected-attribute columns

analysis
  -l, --label COL         ground-truth column (e.g. "qualified") → TPR / FPR gaps
  -t, --threshold X       score ≥ X counts as selected (default for scores: above median)
      --impact 0.80       impact-ratio threshold
      --alpha 0.05        significance level
      --min-n 30          minimum group size to trust
      --no-intersections  audit single attributes only

output
      --html FILE         standalone, dark-mode-aware HTML report (charts inline)
      --md FILE           Markdown report (links to SVGs from --svg-dir)
      --json FILE         machine-readable results
      --svg-dir DIR       one SVG chart per dimension
  -q, --quiet             no terminal output
      --strict            exit 1 on warn as well as fail

exit codes: 0 = no adverse impact · 1 = adverse impact found · 2 = input error
```

### As a library

```python
import csv
from equitas import run_audit

rows = list(csv.DictReader(open("decisions.csv")))
audit = run_audit(rows, outcome="approved", attributes=["sex", "race"], label="repaid")

print(audit.status)                      # 'ok' | 'warn' | 'fail'
for dim, group in audit.flagged:
    print(dim, group.name, round(group.impact_ratio, 3), group.p_value)
```

### As a deployment gate

```yaml
# .github/workflows/fairness.yml
- name: Bias audit of the candidate model
  run: |
    python model/score.py --out predictions.csv
    python -m equitas predictions.csv -o selected -a gender,race,age_band --md audit.md --strict
```

If the new model introduces adverse impact, the build fails and the audit report is waiting in `audit.md`.

## Codebase structure

```text
equitas/
├── equitas/                    # the package (stdlib only)
│   ├── __init__.py             # public API: run_audit, Settings, Audit, Group, Dimension
│   ├── __main__.py             # enables `python -m equitas`
│   ├── audit.py                # ★ core engine: outcome parsing, grouping, impact ratios, verdicts
│   ├── stats.py                # Wilson interval, Fisher exact, two-proportion z-test
│   ├── charts.py               # hand-written SVG bar charts (no plotting library)
│   ├── report.py               # renderers: terminal · Markdown · HTML · JSON
│   └── cli.py                  # argparse front-end, file I/O, exit codes
├── examples/
│   ├── make_hiring_data.py     # reproducible synthetic dataset with planted proxy bias
│   └── hiring.csv              # 3,000 synthetic résumé-screening decisions
├── tests/
│   └── test_equitas.py         # unit and end-to-end tests (unittest, no pytest needed)
├── docs/
│   ├── sample-report.md        # generated Markdown report for the demo data
│   ├── sample-report.html      # generated HTML report for the demo data
│   └── img/                    # generated SVG charts and report preview
└── pyproject.toml              # packaging; installs the `equitas` command
```

```mermaid
flowchart TB
    cli[cli.py<br/>parse args · read CSV] --> audit[audit.py<br/>run_audit → Audit]
    audit --> stats[stats.py<br/>wilson · compare_rates]
    cli --> report[report.py<br/>text · md · html · json]
    report --> charts[charts.py<br/>impact_chart → SVG]
    cli --> charts
```

**Data model.** `run_audit()` returns an `Audit`, which holds one `Dimension` per attribute or
intersection. Each `Dimension` holds a list of `Group` results (n, rate, CI, impact ratio,
p-value, status, notes). Every renderer reads only this structure, so adding a new output format
means writing one function.

## Development

```bash
python -m unittest discover tests                       # 17 tests, < 0.1 s
python examples/make_hiring_data.py > examples/hiring.csv
python -m equitas examples/hiring.csv -o advanced -a gender,race -l qualified -q \
       --md docs/sample-report.md --html docs/sample-report.html --svg-dir docs/img
```

## Limitations and responsible use

- **An audit measures outcomes, not intent or causation.** A clean result is evidence, not proof,
  of fairness. A failing result is a reason to investigate, not a legal conclusion.
- **The four-fifths rule is a rule of thumb**, and fairness metrics can conflict with one another
  (selection parity vs. equal error rates). equitas reports both kinds when labels exist; choosing
  between them is a policy decision for people, not the tool.
- **Ground-truth labels can carry bias too.** If "qualified" came from past biased decisions,
  TPR/FPR gaps inherit that bias.
- **Demographic data is sensitive.** Run equitas where the data already lives. It makes no
  network calls and writes nothing except the files you ask for.
- This is not legal advice. For LL144 compliance the audit must be performed by an *independent*
  auditor. equitas gives that auditor, or you, a transparent and reproducible starting point.

## License

MIT
