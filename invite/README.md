<div align="center">

# invite

**Find the wording in job ads that quietly turns people away, and fix it.**

A zero-dependency, explainable linter for job postings, whether a person or an LLM wrote them.
It flags age-coded, gendered, ableist and exclusionary language, checks for missing pay ranges
and accommodation statements, and applies safe fixes automatically.

`Python 3.10+` · `no dependencies` · `~530 lines` · `offline` · `CLI · JSON · Markdown · HTML`

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img alt="invite HTML report: the job ad with problem phrases highlighted by severity, next to a list of what to change and why" src="docs/report-light.png" width="860">
</picture>

</div>

---

## Why this exists

The job ad is the first filter in hiring. Its wording decides who applies, long before any
résumé screen or interview. Most of that filtering is unintentional:

| What's in the ad | What the research and the law say |
|---|---|
| **"Competitive, dominant, fearless"** | In Gaucher, Friesen & Kay (2011), ads with masculine-coded wording were rated less appealing by women and lowered their sense of belonging. The candidates' ability was the same. |
| **"Young, energetic, digital native, recent grad"** | The EEOC regulation on help-wanted notices (29 CFR 1625.4) names terms like these as deterring applicants aged 40+. |
| **"Native English speaker", "no accent"** | Treated as national-origin discrimination when fluency is what the job actually needs. |
| **"Must be able to stand", "valid driver's licence"** | Under the ADA, a requirement should be an *essential function*, offered with reasonable accommodation. |
| **"Competitive salary, DOE"** | A growing list of US states, and the EU Pay Transparency Directive, now require posted pay ranges. Pay secrecy also widens gender and racial pay gaps. |
| **12 bullet-point "requirements"** | Long must-have lists discourage qualified people who don't tick every box. |

More job ads are now drafted by LLMs, which reproduce these patterns at scale. `invite` is
a small, transparent guardrail for that. Every finding comes with a **why**, a **what to
write instead** and, where one exists, a **source**. It is not a black-box score.

## What it does

```mermaid
flowchart LR
    A[Job ad<br/>.txt .md .html stdin] --> B[analyze]
    subgraph B[checks.py]
      direction TB
      P[Phrase rules<br/>22 regex rules] --> S[Score<br/>100 − weighted penalties]
      G[Gender-coded words<br/>Gaucher 2011 lexicon] --> S
      T[Structure<br/>pay · EEO · accommodation<br/>degree · requirement count] --> S
      R[Readability<br/>Flesch · length] --> S
    end
    B --> O1[Terminal]
    B --> O2[Markdown]
    B --> O3[JSON for CI / ATS]
    B --> O4[Annotated HTML]
    B --> F[--fix<br/>safe rewrites only]
```

| Check | Examples | Severity |
|---|---|---|
| **Age** | young, digital native, recent graduate, energetic, "no more than 6 years' experience" | high / medium |
| **National origin** | native English speaker, no accent, citizens only | high / medium |
| **Gendered language** | he/she, his or her, salesman, chairman, guys, bare "he will…" | medium |
| **Gender-coded balance** | 50 masculine and 48 feminine stems from Gaucher et al. | medium if masculine-heavy |
| **Disability** | must be able to stand/see/hear, able-bodied, lifting limits, driver's licence | medium / low |
| **Culture signals** | rockstar, ninja, work hard play hard, beer, culture fit, "we're a family" | medium / low |
| **Pay transparency** | no salary range anywhere in the ad | high |
| **Requirements** | hard degree requirement without "or equivalent", more than 8 must-haves | medium |
| **Inclusion statements** | missing EEO statement, no way to request accommodations | low |
| **Clarity** | Flesch reading ease below 30, ads over 700 words | low |

**Scoring:** start at 100. Each rule that fires deducts 15 (high), 7 (medium) or 3 (low).
Repeats of the same rule count at a discount and never more than double. Grades:
**Inviting** ≥ 85 · **Needs polish** ≥ 65 · **Needs work** below that.

## Quick start

```bash
cd invite
python3 -m invite examples/before.md          # no install needed
pip install .                                 # optional: adds the `invite` command
```

```text
$ invite examples/before.md
invite · before.md
Score 0/100  ░░░░░░░░░░░░░░░░░░░░  Needs work
125 words · reading ease 60.1 · masculine-coded (8 masc / 0 fem)

Masculine-coded: fearless → open to new ideas, competitive → high-performing, dominate → well-established, …

HIGH   age             L3 "young"
       States a preference for younger people. Describe the work, not the worker: 'curious', 'eager to learn'.
HIGH   origin          L9 "Native English speaker"
       Native-speaker requirements exclude by national origin; the job needs fluency. Write 'fluent in English (written and spoken)'.
HIGH   age            L10 "Digital native" → Comfortable with modern digital tools
…
3 issue(s) can be fixed automatically: invite --fix before.md
```

### Before and after

| | [`examples/before.md`](examples/before.md) | [`examples/after.md`](examples/after.md) |
|---|---|---|
| Score | **0 / 100**, Needs work | **100 / 100**, Inviting |
| Issues | 24 | 0 |
| Gender coding | masculine (8 / 0) | communal (0 / 4) |
| Pay | "Competitive salary, DOE" | $145,000–$170,000 + equity |
| Requirements | 11 must-haves, degree required | 5 must-haves + "nice to have", degree *or equivalent* |

The rewrite is no longer, and it says more: team size, on-call rota, learning budget,
parental leave, and how to ask for an accommodation.

## Usage

```bash
invite ad.md                         # colour report in the terminal
invite ad.html -f html -o report.html  # annotated, self-contained page to share with a recruiter
invite ads/*.md -f md >> $GITHUB_STEP_SUMMARY   # a table per ad
invite ads/*.md -f json              # machine-readable, for an ATS or dashboard
invite ad.md --fix -o ad.fixed.md    # apply only the always-safe rewrites
cat ad.txt | invite -                # stdin
invite ads/*.md --min-score 70       # exit 1 if any ad scores below 70 (CI gate)
```

`--fix` changes only what can't go wrong: `salesman → salesperson`, `he or she → they`,
`rockstar → expert` (and it corrects `a` → `an` when needed), `digital native → comfortable
with modern digital tools`. Anything that needs judgment, such as removing an age preference
or adding a real pay range, is left for a person.

**Exit codes:** `0` OK · `1` an ad scored below `--min-score` · `2` the input couldn't be read.

### As a library

```python
from invite import analyze, fix

report = analyze(open("ad.md").read(), name="ad.md")
report.score, report.grade, report.coding      # 0, 'Needs work', 'masculine-coded'
for f in report.issues:
    print(f.severity, f.rule, f.line, f.text, f.suggest)
clean = fix(report)
```

### In a pipeline that generates ads with an LLM

Run `analyze()` on every draft and send the findings back to the model as revision notes:

```python
report = analyze(draft)
if report.score < 85:
    notes = "\n".join(f"- {f.text or f.category}: {f.why} {f.suggest}" for f in report.issues)
    draft = llm.revise(draft, notes)   # your model call
```

## Codebase structure

```text
invite/
├── invite/
│   ├── __init__.py     public API: analyze(), fix(), Report, Finding
│   ├── __main__.py     `python -m invite` entry point
│   ├── rules.py        THE CATALOGUE: every rule, word list, source and safe replacement (data only)
│   ├── checks.py       the engine: phrase matching, gender-coding balance, structural checks,
│   │                   readability, scoring and --fix
│   ├── report.py       renderers: terminal (ANSI), Markdown, JSON, self-contained HTML
│   └── cli.py          argparse front end, exit codes, CI gate
├── tests/
│   └── test_invite.py  19 unit + CLI tests (stdlib unittest)
├── examples/
│   ├── before.md            a deliberately bad ad
│   ├── before.report.txt    its terminal report
│   ├── before.report.html   its annotated HTML report
│   ├── before.fixed.md      output of --fix (safe rewrites only)
│   └── after.md             a human rewrite that scores 100
├── docs/               README screenshots (light + dark)
└── pyproject.toml      packaging; zero runtime dependencies
```

**Design choices**

- **Rules are data.** Adding a rule means appending one `_rule(...)` line to `rules.py`, and
  the engine, renderers and `--fix` pick it up. Order matters: when two rules overlap, the
  earlier, more specific one wins (`he or she` beats `he`).
- **Explainable by construction.** A finding always carries `why`, `suggest` and, where
  relevant, a `source` key that resolves to a citation in `rules.SOURCES`.
- **Conservative auto-fix.** A rule can only rewrite text if it declares a `replace`. Rules
  that need judgment never touch the ad.
- **Masculine-coded words are hints, not penalties.** Each one is highlighted (`info`), but
  only the overall balance affects the score. One "lead" in an otherwise warm ad is fine.

## Running the tests

```bash
cd invite && python3 -m unittest discover -s tests -v
```

## Limitations and honest caveats

- **English only**, and tuned for US/UK/EU hiring norms. The legal references are context,
  **not legal advice**.
- Word lists are blunt. "Lead" and "analytical" are masculine-coded in the research, yet often
  necessary. Treat them as prompts to check balance, not words to ban.
- A high score means the *wording* is open. It says nothing about whether the hiring process
  behind the ad is fair.
- Context matters. A forklift job may genuinely need lifting, and a federal role may genuinely
  need citizenship. `invite` asks you to say so explicitly, with accommodation, rather than
  assuming.

## Extending

```python
# rules.py — e.g. flag "salary negotiable" without a range as a pay-secrecy cue
_rule("pay.negotiable", "pay", "low", r"\bsalary (is )?negotiable\b",
      "Negotiation without a posted range rewards those most comfortable negotiating.",
      "Post the range, then say where in it you expect to land."),
```

Add a test to `tests/test_invite.py`, then run the suite.
