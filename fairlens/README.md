<div align="center">

# 🔍 fairlens

**A zero-dependency bias audit for automated hiring, lending and screening decisions.**

Point it at a CSV of decisions. Get back a clear PASS / WARN / FAIL per protected group,
backed by the four-fifths rule, confidence intervals and significance tests.

`Python 3.9+` · `standard library only` · `~400 lines` · `CLI · library · CI gate`

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img src="docs/report-light.png" alt="fairlens HTML report showing gender passing and age 40+ failing the four-fifths rule" width="720">
</picture>

</div>

---

## Why this exists

Algorithms now screen résumés, score loan applicants, rank tenants and triage benefit claims.
When they encode bias, it scales silently: thousands of people rejected, none of them told why.

Regulators have noticed:

| Rule | What it asks for |
|---|---|
| **EEOC four-fifths rule** (US, 1978) | A group selected at < 80% of the top group's rate is evidence of adverse impact. |
| **NYC Local Law 144** (2023) | Automated employment decision tools need an annual independent bias audit reporting **impact ratios** by sex and race/ethnicity, including intersections. |
| **EU AI Act** (high-risk systems, incl. hiring & credit) | Providers must examine datasets and outputs for possible biases and keep records. |
| **Colorado AI Act** (2026) | Deployers of high-risk AI must use reasonable care to avoid algorithmic discrimination. |

The math behind a first-pass audit is not hard, but the tooling is usually either a heavyweight
ML framework or a consultant's spreadsheet. **fairlens** is the middle ground: one command that
an HR analyst, a compliance officer, or a CI pipeline can run on any export of decisions,
producing a report a human can actually read.

## What it checks

```mermaid
flowchart LR
    A[decisions.csv] --> B{split by<br/>protected attribute}
    B --> C[selection rate<br/>+ 95% Wilson CI]
    C --> D[impact ratio<br/>vs. top group]
    D --> E{ratio &lt; 0.8?}
    E -- no --> P[✅ PASS]
    E -- yes --> F{p &lt; 0.05?}
    F -- yes --> X[❌ FAIL]
    F -- no --> W[⚠️ WARN]
    C -. n &lt; 30 .-> W
    G[optional ground truth] --> H[TPR / FPR per group<br/>equal-opportunity gap] --> W
```

| Metric | Meaning | Why it matters |
|---|---|---|
| **Selection rate** | Share of the group that got a positive decision. | The raw outcome people experience. |
| **95% CI** (Wilson) | Plausible range for that rate. | Small groups have wide ranges — don't over-read them. |
| **Impact ratio** | Group rate ÷ highest-rate group. | The four-fifths / LL144 headline number. |
| **p-value** | Two-proportion z-test vs. reference group. | Separates real gaps from noise. A low ratio *and* p < 0.05 → **FAIL**. |
| **TPR / FPR** *(needs `--label`)* | Selection rate among truly qualified / unqualified people. | Catches bias that rate parity can hide: are *qualified* people treated equally? |
| **Intersections** *(`--intersect`)* | Every pair of attributes combined, e.g. `gender / age_band`. | Bias often lives where groups overlap. |

The reference group is the highest-rate group **with at least `--min-n` records**, so one
tiny lucky group can't distort every ratio.

## Quick start

```bash
git clone https://github.com/kareemrt/EthicalAI && cd EthicalAI/fairlens

# Audit the bundled synthetic hiring data (bias deliberately planted for age 40+ and disability)
python -m fairlens examples/hiring.csv -a gender -a age_band -a disability -y hired -l qualified
```

No install, no virtualenv, no dependencies. Output (abridged — full version in
[`docs/sample-report.md`](docs/sample-report.md)):

```text
# Bias audit — `hired`
**Overall: ❌ FAIL** · 2,400 decisions · threshold 0.8 (four-fifths rule)

## ✅ gender
| Female    | 1,173 | 350 | 29.8% (27.3%–32.5%) | 0.88 | 0.393    | ... | ✅ |

## ❌ age_band
| 40+       |   842 | 188 | 22.3% (19.6%–25.3%) | 0.63 | 2.18e-11 | ... | ❌ |
- 40+: impact ratio below threshold; gap is statistically significant;
       qualified candidates selected less often
```

fairlens recovers exactly what was planted: **age and disability fail, gender passes.**

<p align="center">
  <img src="docs/charts/gender.svg" alt="Impact ratio by gender: all groups above 0.8" width="45%">
  <img src="docs/charts/age_band.svg" alt="Impact ratio by age band: 40+ at 0.63, below 0.8" width="45%">
</p>

## Usage

```text
python -m fairlens DATA.csv -a ATTR [-a ATTR ...] -y OUTCOME [options]
```

| Option | Default | Description |
|---|---|---|
| `-a, --attr` | — | Protected attribute column. Repeat for several. Join with `+` for a custom intersection (`-a gender+race`). |
| `-y, --outcome` | — | Decision column. `1 / true / yes / hired / approved / selected / pass` count as positive. |
| `-l, --label` | none | Ground-truth column (1 = actually qualified / repaid) to enable TPR/FPR checks. |
| `--intersect` | off | Also audit every pair of `--attr` columns. |
| `-t, --threshold` | `0.8` | Impact-ratio threshold. |
| `--min-n` | `30` | Groups smaller than this are flagged `small-sample` and can't be the reference. |
| `-f, --format` | `md` | `md`, `html` (self-contained page, light/dark), or `json`. |
| `-o, --out` | stdout | Write the report to a file. |
| `--svg-dir` | none | Also write one impact-ratio chart per attribute. |
| `--strict` | off | Exit non-zero on WARN too, not just FAIL. |

**Exit codes:** `0` pass · `1` fail (or warn with `--strict`) · `2` bad input — so it drops straight into CI.

### As a CI gate

Re-audit a model's decisions on every retrain and block the merge if it regresses:

```yaml
# .github/workflows/bias-audit.yml
- name: Bias audit
  run: PYTHONPATH=fairlens python -m fairlens predictions.csv -a gender -a race --intersect -y approved -f html -o audit.html
- uses: actions/upload-artifact@v4
  if: always()
  with: { name: bias-audit, path: audit.html }
```

### As a library

```python
import csv
from fairlens import audit, to_markdown

rows = list(csv.DictReader(open("decisions.csv")))
result = audit(rows, ["gender", "age_band"], "hired", label="qualified", threshold=0.8)

print(result.status)                       # "FAIL"
for g in result.attributes[1].groups:
    print(g.group, round(g.impact_ratio, 2), g.flags)
# Under 40 1.0 []
# 40+ 0.63 ['adverse-impact', 'significant', 'equal-opportunity-gap']
```

## Codebase structure

```text
fairlens/
├── fairlens/
│   ├── __init__.py      Public API: audit(), to_markdown/html/json/svg()
│   ├── __main__.py      CLI: argument parsing, CSV loading, exit codes
│   ├── metrics.py       All the math — rates, Wilson CI, z-test, flags, PASS/WARN/FAIL
│   └── report.py        Renderers: Markdown, JSON, standalone HTML, SVG bar chart
├── examples/
│   ├── generate.py      Seeded synthetic hiring data with known, planted bias
│   └── hiring.csv       2,400 applicants generated by the script above
├── tests/
│   └── test_fairlens.py Unit tests for stats, flag logic, renderers and CLI
└── docs/
    ├── sample-report.md / .html   Reports produced from examples/hiring.csv
    ├── charts/*.svg               Impact-ratio charts (from --svg-dir)
    └── report-{light,dark}.png    Screenshots used above
```

**Data flow.** `__main__` reads the CSV into a list of dicts → `metrics.audit()` returns plain
dataclasses (`Audit → AttributeAudit → GroupStats`) → any function in `report.py` renders them.
`metrics.py` never does I/O and `report.py` never does math, so each half can be tested,
reviewed or replaced on its own.

| Design choice | Reason |
|---|---|
| Standard library only | Runs on locked-down compliance laptops and minimal CI images; nothing to audit in the supply chain. |
| Wilson interval, not normal approx. | Stays sensible at small *n* and rates near 0 or 1. |
| FAIL needs ratio **and** significance | Avoids false alarms that erode trust in the audit; noisy gaps still surface as WARN. |
| Status rolls up group → attribute → audit | One glanceable verdict, with the detail one level down. |

## Run the tests

```bash
python -m unittest discover -s tests      # 11 tests, < 0.1 s
python examples/generate.py > examples/hiring.csv   # regenerate the sample data
```

## Limits — read before relying on it

- **It measures outcomes, not intent or causes.** A FAIL means "investigate", not "illegal".
  A WARN means "not enough evidence either way". Pair it with human and legal review.
- **You need the demographic data.** If protected attributes weren't collected, consider
  voluntary self-identification surveys; never infer them from names or photos for this purpose.
- **Rate parity isn't the only definition of fair.** Provide `--label` when you have trustworthy
  ground truth, and remember that historical labels can themselves be biased.
- **Many groups → many tests.** With dozens of intersections, some will hit p < 0.05 by chance.
  Treat isolated, marginal FAILs on tiny intersections with care.
- Not a substitute for the *independent* auditor that NYC LL144 requires — but a good way to
  know what that auditor will find before they do.

## Roadmap

- [ ] LL144-style scoring-rate audit for continuous scores (median split)
- [ ] Optional Fisher's exact test for very small groups
- [ ] Multiple-comparison correction (Holm) for wide intersectional audits
- [ ] Historical trend: compare two audits and highlight regressions

---

<sub>Part of <a href="../README.md">EthicalAI</a>. Example data is entirely synthetic.</sub>
