# cardlint

**A linter for AI model cards.** It checks whether a model's documentation tells
the people who deploy it, and the people it affects, what they need to know: what
the model is for, where it fails, who it fails, and who to call when it does.

Zero dependencies · Python 3.9+ · ~400 lines · works offline · CI-ready

<p align="center">
  <img src="docs/scorecard-sparse.svg" alt="cardlint scorecard for a sparse model card: score 25, grade F" width="560">
</p>

---

## The problem

Model cards ([Mitchell et al., 2019](https://arxiv.org/abs/1810.03993)) are the
main way AI builders tell the world what a model is for and where it breaks.
In practice they are often a template with the blanks left in. A
[2024 study of 32,111 Hugging Face model cards](https://www.nature.com/articles/s42256-024-00857-z)
found that the sections on limitations, evaluation and environmental impact are
among the least often completed. Rules like the EU AI Act (Art. 13) now require
providers of high-risk systems to document much of what those sections are meant to hold.

Missing documentation leads to real harm. A résumé screener with no out-of-scope
section gets used to rank nurses. A toxicity filter that hasn't been evaluated by
dialect silences the communities it was meant to protect. A card that says the
model is "unbiased" gets believed.

We ran cardlint on the **50 most-downloaded models on the Hugging Face Hub**
(`python docs/survey.py`):

<p align="center">
  <img src="docs/survey.svg" alt="Bar chart: share of the top 50 Hugging Face model cards passing each cardlint check. License 96%, evaluation 42%, intended use 18%, risks and limitations 16%, subgroup results 2%, human oversight, environmental impact and privacy 0%." width="640">
</p>

Almost every card has a license. Almost none says who the model fails, how a
human should oversee it, what personal data went into it, or what it cost to train.
The median score is **26/100**. (Raw results: [`docs/survey.json`](docs/survey.json).
The sample includes repackaged weights such as GGUF or ComfyUI mirrors, whose cards
often point to an upstream card.)

## What cardlint does

- **Checks 13 disclosures** from the Model Cards paper and EU AI Act Art. 13
  (see [the rubric](#what-it-checks)).
- **Checks content quality, not just headings.** A section that only contains
  `[More Information Needed]`, `TBD` or template comments counts as *empty*.
  An evaluation section with no numbers counts as *weak*.
- **Flags absolute claims** such as "completely unbiased", "100% accurate" or
  "no known limitations", with line numbers.
- **Explains every finding.** Each check has a *why* (who is harmed) and a *fix*
  (what to write), and the top fixes are ranked by points recovered.
- **Fits into your workflow.** Outputs terminal, Markdown (PR comments), JSON
  (dashboards) or an SVG scorecard (README badge). `--fail-under` gates CI.
- **Reads cards from anywhere.** Files, folders, stdin, or straight from the
  Hub with `hf:owner/model`.

## Quickstart

```bash
git clone https://github.com/kareemrt/EthicalAI && cd EthicalAI/cardlint
python -m cardlint examples/sparse_card.md          # no install needed
pip install .                                       # optional: adds a `cardlint` command
```

```text
$ cardlint examples/sparse_card.md
cardlint · examples/sparse_card.md
Score 25/100  Grade F  █████░░░░░░░░░░░░░░░

  ~ weak     Model details                        L14  "Model Details": only 8 words (aim for 25+)
  ~ weak     Intended use                         L26  "Direct Use": only 5 words (aim for 25+)
  ○ empty    Out-of-scope use                     L30  "Out-of-Scope Use": only template filler ([More Information Needed])
  ~ weak     Training data                        L40  "Training Details": only 9 words (aim for 25+)
  ~ weak     Evaluation results                   L46  "Evaluation": only 9 words (aim for 20+)
  ✗ missing  Subgroup (disaggregated) results          no section found
  ○ empty    Risks & limitations                  L34  "Bias, Risks, and Limitations": only template filler ([More Information Needed])
  ✗ missing  Human oversight & recommendations         no section found
  ○ empty    Environmental impact                 L50  "Environmental Impact": only template filler ([More Information Needed])
  ✗ missing  Privacy & personal data                   no section found
  ✓ pass     License                                   front matter `license: mit`
  ✗ missing  Contact & accountability                  no section found
  ! fail     No absolute claims                   L12  absolute claim: "completely unbiased" (L12)

Top fixes
  1. Risks & limitations: Describe concrete failure modes, biases found, and conditions where accuracy drops.
  2. Subgroup (disaggregated) results: Break key metrics down by relevant groups (language, age, dialect, skin tone, region...).
  3. Out-of-scope use: List uses you advise against (e.g. high-stakes decisions about people) and why.
  4. Human oversight & recommendations: Explain how humans should review outputs, when to override, and how to report problems.
  5. Intended use: Describe the tasks, users and settings the model was built and tested for.
```

Compare with [`examples/good_card.md`](examples/good_card.md), a fictional
forum-moderation model that documents its weaknesses honestly and scores 100.
Scoring well doesn't mean the model has no problems. It means the card says
what they are, with numbers.

### More ways to run it

```bash
cardlint hf:google-bert/bert-base-uncased        # lint a card on the Hugging Face Hub
cardlint models/ --summary                       # every *.md in a folder, one line each
cardlint README.md -f md > cardlint-report.md    # Markdown report for a PR comment
cardlint README.md -f json                       # machine-readable results
cardlint README.md --svg docs/card-score.svg     # scorecard image for your README
cardlint README.md --fail-under 70               # exit 1 if the score is below 70
cat README.md | cardlint -                       # stdin
```

| Exit code | Meaning |
|:-:|---|
| `0` | Linted successfully (and every card met `--fail-under`, if given) |
| `1` | At least one card scored below `--fail-under` |
| `2` | Usage or I/O error (missing file, network failure, no Markdown found) |

## What it checks

| Check | Weight | Why it matters | Grounded in |
|---|:-:|---|---|
| Model details | 8 | Readers cannot judge a model whose type, version and developer are unknown. | MC: Model Details; AIA 13(3)(b) |
| Intended use | 12 | Without a stated purpose, deployers use the model where it was never validated. | MC: Intended Use; AIA 13(3)(b)(i) |
| Out-of-scope use | 8 | Foreseeable misuse is where most real-world harm happens. | MC: Intended Use; AIA 13(3)(b)(iii) |
| Training data | 10 | Data shapes behaviour: provenance, consent and coverage gaps live here. | MC: Training Data; AIA 13(3)(b)(vi) |
| Evaluation results | 12 | Unquantified claims of quality cannot be checked or compared. *Requires numbers.* | MC: Metrics / Quantitative Analyses; AIA 13(3)(b)(ii) |
| Subgroup (disaggregated) results | 10 | Averages hide who the model fails; that is how biased systems ship. *Requires numbers.* | MC: Factors / Quantitative Analyses; AIA 13(3)(b)(v) |
| Risks & limitations | 12 | Users who don't know where a model breaks will over-trust it. | MC: Ethical Considerations / Caveats; AIA 13(3)(b)(iii) |
| Human oversight & recommendations | 8 | People affected by outputs need a human who can review, override or appeal. | MC: Caveats and Recommendations; AIA 13(3)(d), Art. 14 |
| Environmental impact | 5 | Training and serving cost real energy; undisclosed costs cannot be weighed. *Requires hours, kWh or CO2.* | HF: Environmental Impact; AIA 13(3)(e) |
| Privacy & personal data | 5 | People in the data have a right to know how their information was handled. | MC: Ethical Considerations; GDPR Art. 13-14 |
| License | 5 | Downstream users need to know what they may legally do. | HF: license metadata |
| Contact & accountability | 5 | Affected people need someone accountable to report harms to. | MC: Model Details; AIA 13(3)(a) |
| No absolute claims | 5 | "Unbiased" or "100% accurate" cannot be true and misleads the people who rely on it. | MC: Ethical Considerations |

*MC = Model Cards for Model Reporting · AIA = EU AI Act, Regulation (EU) 2024/1689 · HF = Hugging Face model card template.*
These references show where each expectation comes from. They are **not** a
legal compliance assessment.

### How a check is judged

```mermaid
flowchart TD
    A[Check] --> B{Matching heading?}
    B -- yes --> C{Real words after removing<br/>placeholders and comments}
    C -- "none / only filler" --> E[○ empty · 0 pts]
    C -- "fewer than the minimum" --> W[~ weak · ½ pts]
    C -- enough --> D{Needs evidence?<br/>numbers, kWh, CO2...}
    D -- "missing" --> W
    D -- "present / not needed" --> P[✓ pass · full pts]
    B -- no --> F{Front-matter key or<br/>a passing mention?}
    F -- yes --> W
    F -- no --> M[✗ missing · 0 pts]
```

Nested headings count toward their parent, so `## Uses` → `### Direct Use`
is treated as one section. The score is points earned ÷ points possible, scaled to 100.
Grades: **A** ≥ 90 · **B** ≥ 75 · **C** ≥ 60 · **D** ≥ 40 · **F** below 40.

## Use it in CI

Lint your model card on every pull request and fail the build if documentation slips:

```yaml
# .github/workflows/model-card.yml
name: model card
on: [pull_request]
jobs:
  cardlint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install "git+https://github.com/kareemrt/EthicalAI#subdirectory=cardlint"
      - run: cardlint README.md --fail-under 70 -f md >> "$GITHUB_STEP_SUMMARY"
```

## Python API

```python
from cardlint import lint, parse

report = lint(parse(open("examples/sparse_card.md").read(), source="sparse_card.md"))
print(report.score, report.grade)          # 25 F
for r in report.fixes(3):                  # biggest wins first
    print(r.check.title, "->", r.check.fix)
```

The rubric is plain data in [`cardlint/rubric.py`](cardlint/rubric.py). To adapt it
for your organisation (add a check, change a weight, require a "Medical use"
section), pass your own tuple of `Check`s to `lint(card, rubric=...)`.

## Architecture

```mermaid
flowchart LR
    IN["Markdown card<br/>file · folder · stdin · hf:id"] --> P["parse.py<br/>front matter + sections"]
    P --> S["score.py<br/>judge each check"]
    R["rubric.py<br/>13 checks as data"] --> S
    S --> REP["Report<br/>score · grade · fixes"]
    REP --> O["render.py<br/>text · md · json · svg"]
```

Each stage is a pure function over plain dataclasses (`Card` → `Report`), so each
stage can be tested and replaced on its own. No network access is needed except
for `hf:` targets and the optional survey.

## Codebase structure

```text
cardlint/
├── cardlint/              the package (~400 lines, standard library only)
│   ├── __init__.py        public API: parse(), lint(), Card, Report
│   ├── __main__.py        enables `python -m cardlint`
│   ├── cli.py             argument parsing, input loading (file/dir/stdin/hf:), exit codes
│   ├── parse.py           Markdown → Card: YAML front matter + nested heading sections
│   ├── rubric.py          the 13 checks as data: headings, weights, why, fix, references
│   ├── score.py           judges each check (pass/weak/empty/missing/fail) and grades
│   └── render.py          terminal text, Markdown, JSON and SVG scorecard output
├── examples/
│   ├── good_card.md       a thorough, honest card (fictional) that scores 100
│   └── sparse_card.md     a typical half-filled template with an overclaim
├── docs/
│   ├── survey.py          lints the top-N Hub models and draws survey.svg
│   ├── survey.json        raw survey results (scores per card, counts per check)
│   ├── survey.svg         chart used above
│   └── scorecard-*.svg    scorecards generated with --svg
├── tests/
│   └── test_cardlint.py   20 unit tests: parsing, each judgement path, CLI, outputs
├── pyproject.toml         packaging; installs the `cardlint` command
└── LICENSE                MIT
```

Run the tests with `python -m unittest discover tests` from `cardlint/`. CI runs
them on Python 3.9 and 3.13 ([`.github/workflows/cardlint.yml`](../.github/workflows/cardlint.yml)).

## Limitations

- **cardlint checks that a disclosure exists, not that it is true.** A card can
  pass by describing limitations that are wrong. Treat a high score as the starting
  point for a human review, not a replacement for one.
- **Matching is heuristic.** Headings are matched with regular expressions, so an
  unusual section name can be missed. The `mentions` fallback gives partial credit
  in that case, and the rubric is easy to extend.
- **English only** for now: the heading patterns and overclaim phrases are English.
- **Not legal advice.** The EU AI Act references show where each expectation comes
  from. They do not determine whether a system is compliant.

## Roadmap

- Rubric profiles for datasets (Datasheets for Datasets) and AI systems (not just models)
- Per-domain checks (e.g. medical, hiring, credit) loaded from a TOML file
- `--fix` mode that inserts a guided section skeleton for each missing check

## License

MIT. See [LICENSE](LICENSE).
