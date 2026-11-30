# Pedigree

**Know where your training data came from, and whether you're allowed to use it.**

Pedigree audits a dataset manifest (one row per source) and tells you, row by row, whether you have documented permission to train on it. It checks licenses, consent, AI-training opt-outs, personal data and attribution duties. Then it writes out what you need next: a clean manifest, an `ATTRIBUTION.md` and a summary card.

Pure Python standard library · ~500 lines · ~50k records/sec · runs offline

<p align="center"><img src="docs/card.svg" alt="Pedigree summary card: 14 records, 57% usable, 5 pass, 3 warn, 6 block" width="520"></p>

---

## Why this matters

AI models are only as legitimate as the data they learn from, and most teams can't say where theirs came from.

- **Licenses go missing.** Large audits of public AI datasets (e.g. the [Data Provenance Initiative](https://www.dataprovenance.org/)) have found that most datasets on popular hosting sites have missing or wrong license information, and that non-commercial data often ends up in commercially licensed collections.
- **Creators are opting out.** Publishers and artists increasingly signal "do not train" through `robots.txt`, `ai.txt` and TDM reservations. Ignoring those signals harms real people and creates legal exposure.
- **The law now asks.** The EU AI Act requires general-purpose model providers to publish a summary of training content and to respect copyright opt-outs. Data-protection law (GDPR, CCPA) applies to personal data in training sets.

Nobody does this bookkeeping in the moment, and checking it by hand doesn't scale. Pedigree makes it a 2-second check you can run in CI.

## How it works

```mermaid
flowchart LR
    M[manifest<br/>csv · tsv · json · jsonl] --> L[load<br/><i>forgiving column names</i>]
    L --> R[resolve license<br/><i>'CC BY-NC 2.0' → CC-BY-NC-2.0</i>]
    R --> C{rules<br/>for your use + release}
    O[opt-out list] --> C
    C -->|pass| P[✓ usable]
    C -->|warn| W[! usable, review]
    C -->|block| B[✗ drop]
    P & W --> OUT[clean.csv · ATTRIBUTION.md · card.svg · JSON]
    B --> OUT
```

1. **Load.** Reads your manifest. Column names are flexible: `licence`, `rights` and `terms` all mean *license*, and `url`, `link` and `source_url` all mean *source*.
2. **Resolve.** Converts messy license text into four facts: *commercial use? derivatives? credit required? share-alike?* Creative Commons strings are parsed by element (BY/NC/ND/SA), so `Creative Commons Attribution-NonCommercial 3.0` and `cc by-nc 3.0` resolve the same way.
3. **Judge.** Applies rules for **your** situation: what you'll use the model for (`--use commercial|research`) and what you'll release (`--ship model|dataset`).
4. **Report.** Gives each record a verdict and writes the files you need next.

## Quick start

```bash
cd pedigree
python -m pedigree examples/manifest.csv --optout examples/optout.txt
```

```text
Pedigree audit · use=commercial · ship=model · 14 records

  ✗ sunset-beach.jpg  CC-BY-NC-2.0
      BLOCK non-commercial: CC-BY-NC-2.0 forbids commercial use.
  ✗ recipe-blog-post  UNKNOWN
      BLOCK no-license: No license stated. Without one, default copyright applies.
  ✗ news-article-1142  ARR
      BLOCK all-rights-reserved: All rights reserved: needs explicit written permission.
  ! forum-thread-77  CC-BY-4.0
      WARN  personal-data: Contains personal data: confirm a lawful basis (e.g. GDPR Art. 6) and minimize before training.
      WARN  no-author: CC-BY-4.0 requires attribution but no author is recorded.
  ✗ voice-clip-031  CC0-1.0
      BLOCK consent-withdrawn: Consent is 'no'.
  ...
  ✗ artist-portfolio  CC-BY-4.0
      BLOCK opted-out: artstation.example has opted out of AI training.

  ██████████████▓▓▓▓▓▓▓▓▓░░░░░░░░░░░░░░░░░
  ✓ 5 pass   ! 3 warn   ✗ 6 block
  top issues: personal-data ×2, non-commercial ×1, no-license ×1, all-rights-reserved ×1
```

The same data under a research-only policy unblocks the non-commercial photo:

```bash
python -m pedigree examples/manifest.csv --optout examples/optout.txt --use research   # 5 blocked, not 6
```

Produce everything a release needs:

```bash
python -m pedigree data.csv --optout optout.txt \
    --clean usable.csv --attribution ATTRIBUTION.md --svg docs/card.svg
```

To install it as a command (still zero dependencies): `pip install ./pedigree`, then run `pedigree data.csv`.

## The manifest

Any CSV/TSV/JSON/JSONL with one row per item or source. Only `license` and `source` really matter; everything else is optional.

| Field | Also accepted as | Meaning |
|---|---|---|
| `id` | `name`, `title`, `item`, `file` | What the item is |
| `source` | `url`, `source_url`, `link`, `origin` | Where it came from |
| `license` | `licence`, `license_name`, `rights`, `terms` | License as written (any spelling) |
| `author` | `creator`, `owner`, `attribution`, `credit` | Who to credit |
| `consent` | `consented`, `permission` | `no` / `withdrawn` / `false` → blocked |
| `pii` | `contains_pii`, `personal_data`, `has_pii` | `yes` / `true` → review warning |

The opt-out list is a plain text file with one domain per line (`#` comments allowed). Subdomains match, so `example.com` also covers `blog.example.com`.

## Rules

| Code | Level | Fires when |
|---|---|---|
| `no-license` | block | No license is stated. Default copyright applies. |
| `unrecognized-license` | block | The license text can't be mapped to known terms. A human must check it. |
| `all-rights-reserved` | block | Proprietary or "all rights reserved" |
| `non-commercial` | block | NC license **and** `--use commercial` |
| `consent-withdrawn` | block | The consent field says no |
| `opted-out` | block | The source domain is on your opt-out list |
| `no-derivatives` | warn | ND license. Whether training counts as a derivative is legally unsettled. |
| `share-alike` | warn | SA/ODbL/GPL **and** `--ship dataset` (you must keep the license) |
| `personal-data` | warn | The record holds personal data. You need a lawful basis and minimization. |
| `no-author` | warn | The license requires credit but no author is recorded |
| `no-source` | warn | No source recorded, so provenance can't be verified |
| `duplicate` | warn | The same source appears twice (trailing slash and case are ignored) |

`python -m pedigree --licenses` prints the full license matrix:

| License | Commercial | Derivatives | Credit | Share-alike |
|---|:-:|:-:|:-:|:-:|
| CC0 / Public Domain | ✓ | ✓ | | |
| MIT · Apache-2.0 · BSD | ✓ | ✓ | ✓ | |
| CC BY · ODC-By | ✓ | ✓ | ✓ | |
| CC BY-SA · ODbL · GPL-3.0 | ✓ | ✓ | ✓ | ✓ |
| CC BY-ND | ✓ | | ✓ | |
| CC BY-NC (-SA) | | ✓ | ✓ | (✓) |
| CC BY-NC-ND | | | ✓ | |
| All rights reserved / none | | | | |

## Use it in CI

Pedigree exits `1` when any record reaches `--fail-on` (default `block`), `0` otherwise, and `2` on bad input. Add it as a gate before a training run:

```yaml
- name: Training-data provenance gate
  run: python -m pedigree data/manifest.csv --optout data/optout.txt --fail-on block
```

`--json` prints a machine-readable report for dashboards and dataset cards.

## All options

```text
pedigree MANIFEST [--use commercial|research] [--ship model|dataset]
                  [--optout FILE] [--json] [-v]
                  [--clean FILE] [--strict] [--attribution FILE] [--svg FILE]
                  [--fail-on warn|block|never] [--licenses]
```

| Option | Effect |
|---|---|
| `--use` | Intended use of the trained model (default `commercial`, the cautious choice) |
| `--ship` | `model` if you release weights/outputs, `dataset` if you redistribute the data |
| `--clean FILE` | Writes the original rows that passed, plus `pedigree_license` and `pedigree_verdict` columns. Add `--strict` to drop warnings too. |
| `--attribution FILE` | Writes Markdown credits for every usable record whose license requires them |
| `--svg FILE` | Writes a self-contained summary card for a README or dataset card |
| `-v` | Also lists records that pass |

## Codebase structure

```text
pedigree/
├── pedigree/
│   ├── __init__.py     Public API: load, resolve, audit, summarize, Policy
│   ├── __main__.py     Enables `python -m pedigree`
│   ├── manifest.py     Loads CSV/TSV/JSON/JSONL and maps column aliases to a Record
│   ├── licenses.py     License knowledge base, alias table and Creative Commons parser
│   ├── audit.py        Rules: Record + Policy → Result(findings, verdict); summary counts
│   ├── report.py       Terminal text, JSON, ATTRIBUTION.md, clean CSV, SVG card
│   └── cli.py          argparse front end, file outputs, exit codes
├── examples/
│   ├── manifest.csv    14 realistic records covering every rule
│   └── optout.txt      Sample opt-out domain list
├── docs/card.svg       Card generated from the example (shown above)
├── tests/test_pedigree.py   Licenses, rules, loaders and CLI end-to-end (stdlib unittest)
└── pyproject.toml      Optional install; no dependencies
```

Data flows one way: `manifest → licenses → audit → report`, with `cli` wiring it together. Each module has one job, so adding a rule is one `add(...)` line in `audit.check`, and adding a license is one line in `licenses.KNOWN` or `ALIASES`.

Use it as a library:

```python
from pedigree import load, audit, summarize, Policy

results = audit(load("data.csv"), Policy(use="research", optout=frozenset({"example.com"})))
usable = [r.record for r in results if r.verdict != "block"]
print(summarize(results))
```

## Tests

```bash
cd pedigree && python -m unittest discover -s tests -v
```

## Limits and honesty

- **This is not legal advice.** Pedigree checks what your manifest *claims*. It can't confirm that the license someone attached is valid, or that the uploader had the right to grant it.
- **Opt-outs must be supplied.** Pedigree doesn't crawl `robots.txt` or `ai.txt` (it stays offline and deterministic). Gather opt-outs with your own crawler, or from registries, and pass them in with `--optout`.
- **Cautious by default.** Unknown means blocked. A false "block" costs you a manual review. A false "pass" could cost a creator their rights.
- **"Unsettled" is flagged, not decided.** Whether training is fair use, or creates a derivative work, depends on jurisdiction and is still being litigated. Pedigree flags it as `warn` so a human decides.

## License

MIT
