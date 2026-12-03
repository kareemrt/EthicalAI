<div align="center">

# ⚖️ fairgauge

**A zero-dependency bias audit for automated decisions.**
Point it at a CSV of who an algorithm said *yes* to — get a plain-English verdict,
a statistical report, and a CI-ready exit code.

`Python ≥ 3.9` · `stdlib only` · `~450 lines` · `MIT`

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/report-dark.png">
  <img alt="fairgauge HTML report: FAIL verdict, findings list, and a selection-rate chart by race with the 80% threshold line" src="docs/assets/report-light.png">
</picture>

---

## Why this exists

Algorithms now screen résumés, approve loans, set insurance prices and decide who gets
benefits reviewed. When they're biased, the harm is quiet and lands at scale: a model
that ranks older applicants slightly lower never sends a rejection letter saying so.

Regulators have noticed:

| Rule | What it asks for |
|---|---|
| **NYC Local Law 144** (in force since 2023) | Annual independent *bias audit* of automated employment decision tools, with selection/scoring rates and **impact ratios** per sex, race/ethnicity and their intersection — published publicly. |
| **EU AI Act** (high-risk obligations phasing in from 2026) | Hiring, credit and essential-service systems must examine data and outputs for bias and keep records. |
| **US EEOC "four-fifths rule"** (since 1978) | A selection rate below **80 %** of the highest group's is evidence of adverse impact. |
| **Colorado AI Act** | Deployers of high-risk AI must use reasonable care to prevent algorithmic discrimination. |

Big fairness toolkits exist, but they pull in heavy ML stacks and aim at data scientists.
The people who most need a first answer — an HR team, a small lender, a civic-tech group,
a journalist with a FOIA'd spreadsheet — need something they can **run in one line and read
without a statistics degree**. That's fairgauge.

> **fairgauge is a screening tool, not a legal opinion.** A clean report is not a compliance
> certificate, and a failing one is a reason to investigate, not proof of intent.

## What it does

```mermaid
flowchart LR
    A[CSV<br/>one row per person] --> B[Decide<br/>yes/no or score → cut-off]
    B --> C[Group<br/>by each attribute<br/>+ optional intersections]
    C --> D[Measure<br/>rate · 95% CI · impact ratio<br/>p-value · TPR / FPR]
    D --> E{Judge}
    E -->|ratio < 0.8 and significant| F[FAIL]
    E -->|ratio < 0.8, small sample<br/>or opportunity gap| G[WARN]
    E -->|tiny / unknown group| H[INFO]
    F & G & H --> I[Reports<br/>terminal · HTML · MD · JSON<br/>+ exit code]
```

| Check | Question it answers | Needs labels? |
|---|---|:-:|
| **Selection rate** + Wilson 95 % interval | How often does each group get a *yes*? | – |
| **Impact ratio** (four-fifths rule) | Is any group's rate below 80 % of the best-treated group? | – |
| **Two-proportion z-test** | Is that gap bigger than chance would produce? | – |
| **Equal opportunity** (TPR gap) | Among people who *were* qualified, are some groups passed over more? | ✓ |
| **False-positive rate** | Who gets waved through when they shouldn't? (reported) | ✓ |
| **Intersections** (`--intersections`) | Does bias hide in combinations, e.g. *Black × 55+*? | – |

### Design choices that matter

- **FAIL needs two things:** a ratio under the threshold *and* statistical significance.
  A 4-person group with one rejection becomes a **WARN — "collect more data"**, not a false alarm.
- **Small groups are reported, not judged.** Categories under 2 % of the sample (LL 144's
  allowed exclusion) and unknown/blank values are listed with their counts so nobody disappears silently.
- **Scores just work.** Pass `--threshold 0.6`, or omit it and fairgauge uses LL 144's
  *scoring rate* (share of each group scoring above the sample median).
- **Readable output first.** Every finding is a sentence: *"Selected at 24.5 % vs 38.6 % for <40
  (impact ratio 0.64 < 0.80; p = 3.5e-07)."*

## Quick start

```bash
git clone https://github.com/kareemrt/EthicalAI && cd EthicalAI/fairgauge

# No install needed — run the bundled synthetic hiring example
python -m fairgauge examples/hiring.csv \
  --attrs gender race age_band --pred score --label qualified \
  --threshold 0.6 --html report.html
```

```text
fairgauge · 2500 rows · decision: score >= 0.6 · overall rate 35.6%
VERDICT: FAIL

  ✗ [race] Black: Selected at 26.2% vs 37.8% for White (impact ratio 0.69 < 0.80; p=1.07e-05).
  ✗ [age_band] 55+: Selected at 24.5% vs 38.6% for <40 (impact ratio 0.64 < 0.80; p=3.54e-07).
  ! [race] Black: Qualified candidates are selected 55.6% of the time vs 73.1% for the best-served group (equal-opportunity gap 0.18).
  ! [age_band] 55+: Qualified candidates are selected 53.6% of the time vs 73.6% for the best-served group (equal-opportunity gap 0.20).
  · [gender] Reported but not judged: (unknown) (unknown category, n=31).
  · [race] Reported but not judged: Native American (under 2% of sample, n=41).

── age_band (reference: <40) ────────────────────
  Group     n  Share  Selected   Rate  Impact ratio   p-value    TPR    FPR
  <40    1372  54.9%       530  38.6%          1.00         1  73.6%  15.2%
  40-54   745  29.8%       266  35.7%          0.92     0.185  70.3%  14.2%
  55+     383  15.3%        94  24.5%          0.64  3.54e-07  53.6%   5.2%
```

The sample data was generated with a **known, planted bias** against applicants who are
Black or 55+ ([`make_hiring_data.py`](examples/make_hiring_data.py)); fairgauge finds exactly
those two and nothing else. See the full [Markdown report](examples/report.md).

Install as a command (optional): `pip install .` → `fairgauge data.csv --attrs ...`

## Usage

### Input

Any CSV with a header row, one row per person:

| column | role | examples |
|---|---|---|
| protected attributes | `--attrs` (one or more) | `gender`, `race`, `age_band`, `disability` |
| model output | `--pred` | `yes`/`no`, `1`/`0`, `hired`/`rejected`, or a numeric score |
| ground truth *(optional)* | `--label` | `qualified`, `repaid`, `eligible` |

### Options

| flag | default | meaning |
|---|---|---|
| `--threshold X` | median | score ≥ X counts as selected |
| `--intersections` | off | also audit every pair of attributes |
| `--ratio R` | `0.8` | impact-ratio threshold |
| `--alpha A` | `0.05` | significance level for FAIL |
| `--min-share S` | `0.02` | groups below this share are reported, not judged |
| `--tpr-gap G` | `0.10` | tolerated equal-opportunity gap |
| `--html / --md / --json FILE` | – | write reports (`--json -` prints to stdout) |
| `--strict` | off | also exit non-zero on WARN |
| `--quiet` | off | no terminal summary |

**Exit codes:** `0` pass/warn · `1` fail (or warn with `--strict`) · `2` bad input.

### Fairness as a test (CI)

Because it exits non-zero on failure, fairgauge can gate a model release the same way unit
tests gate code:

```yaml
# .github/workflows/fairness.yml
- run: python my_model.py --score holdout.csv > predictions.csv
- run: python -m fairgauge predictions.csv --attrs sex race --pred score --label outcome --html audit.html
- uses: actions/upload-artifact@v4
  with: { name: bias-audit, path: audit.html }
```

### Python API

```python
from fairgauge import Config, audit, load_csv
from fairgauge.report import to_html

result = audit(load_csv("loans.csv"), Config(attrs=["race", "sex"], pred="approved", label="repaid"))
print(result.verdict)                    # "PASS" | "WARN" | "FAIL"
for f in result.findings:
    print(f.level, f.attribute, f.group, f.message)
open("audit.html", "w").write(to_html(result, title="Loan model Q3"))
```

## Codebase structure

```
fairgauge/
├── fairgauge/              the package — stdlib only
│   ├── __init__.py         public API: audit, Config, Audit, load_csv
│   ├── __main__.py         enables `python -m fairgauge`
│   ├── cli.py              argument parsing, writes reports, sets exit code
│   ├── data.py             CSV loading, yes/no parsing, score → decision, group keys
│   ├── audit.py            core logic: per-group stats, reference group, findings, verdict
│   ├── stats.py            Wilson interval + two-proportion z-test (≈30 lines, math only)
│   └── report.py           renderers: terminal table, Markdown, JSON, self-contained HTML/SVG
├── examples/
│   ├── make_hiring_data.py reproducible synthetic dataset with planted bias (seeded)
│   ├── hiring.csv          2,500 synthetic applicants
│   ├── report.html         generated HTML report (open in a browser)
│   └── report.md           generated Markdown report
├── tests/
│   └── test_fairgauge.py   unittest suite: stats, parsing, verdict logic, renderers, CLI
├── docs/assets/            README screenshots
└── pyproject.toml          packaging + `fairgauge` console script
```

**Data flow:** `cli.py` → `data.load_csv` → `audit.audit()` *(uses `data.binarize`, `data.group_key`, `stats.*`)* → `Audit` dataclass → any `report.to_*` renderer.

The `Audit` object is plain dataclasses all the way down (`Audit → Attribute → Group`, plus a
flat list of `Finding`s), so `result.to_dict()` gives you the full JSON-serialisable result for
dashboards or archival.

## Running the tests

```bash
python -m unittest discover -s tests -v     # 15 tests, < 0.1 s
```

## Method notes & limitations

- **Impact ratio** = group selection rate ÷ highest selection rate among judged groups (LL 144's definition).
- **p-values** come from a pooled two-proportion z-test against the reference group; with many
  groups, consider a stricter `--alpha` (e.g. Bonferroni: `0.05 / number_of_groups`).
- **Group fairness ≠ individual fairness.** Passing these checks doesn't mean every individual
  decision was fair, and different fairness criteria can be mathematically incompatible.
- **You need the demographic data** to audit. Collect it voluntarily, store it separately from
  decision inputs, and never feed it back into the model.
- **Proxies matter.** Removing `race` from a model's inputs doesn't remove bias carried by ZIP code,
  school or name — which is exactly why you audit *outputs*.

## Roadmap

- [ ] Regression-style outcomes (e.g. salary offers, credit limits)
- [ ] Calibration-by-group check for risk scores
- [ ] LL 144-formatted summary table export
- [ ] Bootstrap intervals for impact ratios

## License

MIT — use it, fork it, audit something.
