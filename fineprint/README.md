<div align="center">

# 🔎 fineprint

**Read the fine print before it reads you.**

An explainable, offline scanner for Terms of Service and privacy policies,
with a **diff mode** that catches the clauses companies add in "routine" updates,
like permission to train AI on your content.

`Python ≥ 3.9` · `zero dependencies` · `~700 lines` · `MIT`

<img src="docs/diff-light.png" alt="fineprint diff report: a note-taking app's terms went from grade A to F after an update added AI training, a perpetual license, and forced arbitration" width="720">

</div>

---

## Why this exists

Almost nobody reads Terms of Service. One study estimated it would take the average
person **~76 working days a year** to read every privacy policy they agree to
(McDonald & Cranor, 2008), and that was before every app added an AI feature.

That gap is now where consent quietly disappears. Between 2023 and 2025, updates to
the terms of several widely used services (Zoom, Adobe, X and WeTransfer among them)
drew public backlash after users noticed language that could be read as permitting
**AI training on their content**. Several companies later clarified or rewrote the
clauses, but only because someone happened to read them closely.

`fineprint` is that someone, automated:

| Who | What they get |
|---|---|
| **Individuals** | A plain-English verdict on any policy in seconds, with every claim backed by the exact sentence and line number. |
| **Journalists & advocates** | A diff that shows precisely what a company changed between versions, ready to quote. |
| **Teams & procurement** | A CI/cron check that fails when a vendor you depend on adds high-risk terms. |
| **Educators** | A transparent, readable rule set to teach what risky clauses look like. |

### Design principles

- **Explainable, not magic.** Every finding quotes its evidence and says *why* it matters. No black-box model deciding what you consented to.
- **Offline & private.** Nothing leaves your machine. Pasting a policy into a cloud AI to check whether it sends data to cloud AIs would be a little ironic.
- **Negation-aware.** "We do **not** sell your data" is a protection, not a risk.
- **Lightweight.** Standard library only. Reads a 10,000-word policy in milliseconds.

---

## Quick start

```bash
cd fineprint
pip install .                     # or skip install and use: python -m fineprint

fineprint scan examples/quillnote-2026.md                     # one policy
fineprint diff examples/quillnote-2025.md examples/quillnote-2026.md   # what changed?
fineprint scan https://example.com/terms -f html -o report.html        # URLs & HTML work too
pbpaste | fineprint scan -                                     # or stdin
fineprint rules                                                # what it looks for, and why
```

### Example: catching a "routine update"

`examples/` contains two versions of the terms for *Quillnote*, a fictional notes app.
The 2026 version arrives as an innocent "we've updated our terms" email:

```text
$ fineprint diff examples/quillnote-2025.md examples/quillnote-2026.md

  fineprint diff · examples/quillnote-2025.md → examples/quillnote-2026.md
  Grade A → F  (100 → 18, ▼ 82)

  NEW RISK        ▲ Your content may be used to train AI
                  L16   “To provide smarter features, we may use Your Content, including notes and
                         voice recordings, to train and improve our machine learning models and…”

  NEW RISK        ▲ Perpetual or irrevocable license to your content
                  L10   “You grant Quillnote and its affiliates a worldwide, royalty-free, perpetual
                         and irrevocable license to host, store, reproduce, modify, create…”

  NEW RISK        ▲ Forced arbitration / class-action waiver
                  L36   “Any dispute will be resolved by binding arbitration, and you waive any…”

  NEW RISK        ■ Humans may read or listen to your content
                  L18   “Our trained contractors may review samples of your conversations…”
  …
  LOST PROTECTION ✓ Promises not to train AI on your content
  LOST PROTECTION ✓ Advance notice before changes
```

Full outputs: [text](docs/sample-diff.txt) · [JSON](docs/sample-diff.json) ·
[HTML diff](docs/sample-diff.html) · [HTML report](docs/sample-report.html) · [Markdown](docs/sample-report.md)

<div align="center">
<img src="docs/report-dark.png" alt="fineprint single-policy report in dark mode" width="640">
<br><sub>HTML reports are self-contained single files and follow the reader's light/dark preference.</sub>
</div>

---

## How it works

```mermaid
flowchart LR
    A["📄 Policy<br/>file · URL · stdin"] --> B["load()<br/>HTML → text"]
    B --> C["clauses()<br/>sentences + line numbers"]
    C --> D{"For each rule"}
    D -->|trigger matches| E{"context<br/>present?"}
    E -->|yes| F{"negated?<br/>'we do not…'"}
    F -->|no| G["✔ Finding<br/>rule + evidence"]
    F -->|yes| H["skip: a GOOD rule<br/>credits it instead"]
    G --> I["Report<br/>score · grade"]
    I --> J["text · md · json · html"]
```

1. **Load.** Files, URLs and stdin are accepted; HTML is reduced to text with the standard-library parser (scripts and styles dropped).
2. **Split.** Wrapped paragraphs are re-joined, headings and bullets are recognized, and each sentence keeps the line it starts on, so every quote is traceable.
3. **Match.** Each rule is a `trigger` regex plus an optional `context` regex that must co-occur in the same sentence (e.g. *train* **and** *model/AI*). Risk rules are cancelled when a negation (`not`, `never`, `won't`…) appears just before the trigger.
4. **Score.** Start at 100; each rule counts **once** no matter how often it matches, so long documents aren't punished for length.

### Scoring

| Severity | Points | Meaning |
|---|---|---|
| ▲ **High** | −15 | Rights over you or your work that are hard or impossible to take back |
| ■ **Medium** | −7 | Broad, one-sided, or open-ended terms |
| ● **Low** | −3 | Vague language or consent-by-default |
| ✓ **Good** | +4 | Protections in your favor |

Grades: **A** ≥ 90 · **B** ≥ 75 · **C** ≥ 60 · **D** ≥ 40 · **F** < 40.
**Any high-severity risk caps the grade at C**, so a policy that sells your data can't
earn a B by also promising advance notice.

### Diff mode

```mermaid
flowchart LR
    O["old version"] --> SO["scan"] --> C{"compare<br/>rule by rule"}
    N["new version"] --> SN["scan"] --> C
    C --> W["🔴 Got worse<br/>new risk · lost protection"]
    C --> R["🟡 Reworded<br/>same risk, new sentence"]
    C --> B["🟢 Got better<br/>risk removed · new protection"]
```

`--fail-on high|medium|low` exits with code **2** when a risk at or above that level is
found (in `diff`, only *newly* worse items count). That makes `fineprint` a drop-in
watchdog. [`examples/watch-terms.yml`](examples/watch-terms.yml) is a ready-to-copy
GitHub Actions workflow that snapshots a vendor's terms weekly and fails, with a Markdown
summary, when something new and risky appears.

---

## What it detects

| | Rule | Flags language like… |
|---|---|---|
| ▲ | `ai-training` | "use your content to **train** our **models**", "AI training" |
| ▲ | `perpetual-license` | "**perpetual**, **irrevocable** license" |
| ▲ | `data-sale` | "we may **sell** your personal information" |
| ▲ | `forced-arbitration` | "**binding arbitration**", "waive… **class action**" |
| ■ | `ai-outputs-ownership` | "**outputs** generated… may be **reused** by us" |
| ■ | `third-party-sharing` | "**share** data with advertising **partners**" |
| ■ | `human-review` | "**contractors** may **review** your conversations" |
| ■ | `biometrics` | "**facial geometry**", "**voiceprint**" |
| ■ | `unilateral-changes` | "**modify** these terms **at any time**" |
| ■ | `retention-after-deletion` | "**retain** copies in **backups** after you delete" |
| ■ | `sublicense` | "**sublicense**", "**derivative works**" |
| ● | `vague-purpose` | "**for any purpose**", "**including but not limited to**" |
| ● | `implied-consent` | "**by using** the service you **agree**" |
| ✓ | `no-ai-training` | "we **never** use your data to **train** models" |
| ✓ | `opt-out` | "you can **opt out** / **turn off**" |
| ✓ | `no-sale` | "we **do not sell** your data" |
| ✓ | `deletion-right` | "**request deletion** of your data" |
| ✓ | `advance-notice` | "notify you **30 days** before changes take effect" |

Run `fineprint rules` for the full plain-English explanation of each.

---

## Use it as a library

```python
from fineprint import scan, compare, load

report = scan(load("terms.html"), source="terms.html")
print(report.grade, report.score)
for f in report.risks:
    print(f.rule.severity, f.rule.title, f.clauses[0].line, f.clauses[0].text)

diff = compare(scan(load("v1.txt")), scan(load("v2.txt")))
if diff.worse:
    alert_my_team(diff)
```

---

## Codebase structure

```text
fineprint/
├── fineprint/              the package (standard library only)
│   ├── rules.py            ◆ the rule catalog: pure data (id, severity, regexes, plain-English "why")
│   ├── scan.py             load → split into clauses → match rules → Report (score, grade)
│   ├── diff.py             compare two Reports → worse / reworded / better changes
│   ├── report.py           renderers: terminal (ANSI), Markdown, JSON, self-contained HTML
│   ├── cli.py              `fineprint scan | diff | rules`, --format, --output, --fail-on
│   ├── __init__.py         public API: scan, load, compare
│   └── __main__.py         enables `python -m fineprint`
├── tests/
│   └── test_fineprint.py   positive + negative cases for every rule, clause splitting, diff, CLI
├── examples/
│   ├── quillnote-2025.md   fictional app terms (before)
│   ├── quillnote-2026.md   the same terms after a "routine update"
│   └── watch-terms.yml     GitHub Actions template: weekly ToS watchdog
├── docs/                   sample outputs in every format + screenshots used above
├── pyproject.toml          packaging; installs the `fineprint` command
└── LICENSE                 MIT
```

**Data flow between modules:**

```mermaid
flowchart TB
    cli["cli.py"] --> scan["scan.py"]
    cli --> diff["diff.py"]
    cli --> report["report.py"]
    scan --> rules["rules.py"]
    diff --> scan
    report --> scan
    report --> diff
```

`rules.py` has no dependencies on the rest of the package, so the rule set can be
reviewed by a non-programmer (a lawyer, a privacy advocate) on its own.

---

## Development

```bash
python -m unittest discover -s tests     # 16 tests, < 0.1 s
```

**Adding a rule** takes three steps:

1. Append a `Rule(...)` to `RULES` in `fineprint/rules.py` with a clear `title` and `why`.
2. Add sentences it **should** and **should not** match to `CASES` in `tests/test_fineprint.py`.
   (A test enforces that every rule has cases.)
3. Run the tests.

---

## Limitations & responsible use

- **Not legal advice.** `fineprint` points you to the sentences worth reading; it does not interpret them for a court. The quoted text is always the source of truth.
- **Pattern-based.** Unusual phrasing can slip past, and some matches will be benign in context. Every finding shows its evidence so you can judge for yourself, and a clean result is *not* a guarantee.
- **English only** for now. Rules are regexes, so other languages are a contribution away.
- **Scores compare policies, not companies.** A good score means the *text* is protective, not that the company follows it.

---

<div align="center"><sub>Part of <a href="../README.md">EthicalAI</a>: small tools that put people back in control of how AI uses them.</sub></div>
