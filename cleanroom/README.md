<div align="center">

# 🧪 cleanroom

**Did the model learn it, or did it just memorise the test?**

Find benchmark questions that leaked into a training corpus, and measure how much they inflate a model's score.

![python](https://img.shields.io/badge/python-3.10%2B-3776ab)
![dependencies](https://img.shields.io/badge/dependencies-0-success)
![license](https://img.shields.io/badge/license-MIT-blue)

</div>

---

## The problem

AI systems are bought, regulated and trusted on the strength of **benchmark scores**. Those scores only mean something if the model has never seen the test.

In practice it often has. Training corpora are scraped from the open web, and benchmark questions get copied into blogs, forums, study guides, answer-key threads and GitHub repos. A model that saw the answers during training can score highly through recall, not reasoning. The result:

- **The public is misled** about what AI can actually do.
- **Buyers** (hospitals, schools, governments) pick systems on inflated numbers.
- **Regulators and auditors** who rely on evaluations are working from bad evidence.
- **Researchers** chase gains that turn out to be leakage.

Labs check for this internally, but the tooling is rarely public, and independent evaluators, journalists, dataset maintainers and smaller teams have little to work with.

**cleanroom** is a small, auditable tool anyone can run: point it at a benchmark and a corpus and it tells you which items leaked, where it found them, and how much your score changes once they're removed.

<p align="center"><img src="docs/report.svg" alt="cleanroom terminal report showing 5 of 20 items contaminated and a 42.9-point score gap" width="720"></p>

## Quick start

No install and no dependencies. Python 3.10+ is all you need.

```bash
cd cleanroom
python -m cleanroom examples/benchmark.jsonl examples/corpus --scores examples/scores.jsonl
```

Or install the `cleanroom` command:

```bash
pip install ./cleanroom
cleanroom my_benchmark.jsonl /data/crawl/ --scores model_results.csv
```

## What you get

| Question | How cleanroom answers it |
|---|---|
| **Which items leaked?** | Each item gets an *overlap score*: the share of its word n-grams found anywhere in the corpus. |
| **How badly?** | Items are graded `clean`, `partial` or `contaminated` using clear, adjustable thresholds. |
| **Where?** | The first corpus file and line containing a match, so a person can check the evidence. |
| **Does it matter?** | Give it per-item results and it compares accuracy on clean vs. leaked items: the **inflation gap**. |
| **What now?** | `--write-clean` writes a decontaminated benchmark you can re-run your model on. |
| **Can I enforce it?** | `--fail-over 0.05` exits non-zero if more than 5% of items are contaminated, for CI. |

### Score inflation

The bundled example shows what's at stake. On paper the model scores 70%. On the items it could not have memorised, it scores 57%.

<p align="center"><img src="docs/inflation.svg" alt="Bar chart: model accuracy is 70% on all items, 57% on clean items, and 100% on contaminated items" width="640"></p>

## How it works

```mermaid
flowchart LR
    B[("Benchmark<br/>.jsonl / .txt")] --> N1["Normalise<br/>casefold · NFKC · strip punctuation"]
    N1 --> I["Index<br/>hash every 13-word window<br/>→ item ids"]
    C[("Corpus<br/>.txt .md .jsonl .gz<br/>files or folders")] --> S["Stream<br/>2,000-line blocks,<br/>overlapping edges"]
    S --> N2["Normalise<br/>same rules"]
    N2 --> L{"Look up each<br/>window's hash"}
    I --> L
    L --> G["Grade<br/>overlap = matched ÷ total"]
    G --> R["Report<br/>text · markdown · json"]
    G --> K["Clean subset<br/>--write-clean"]
    G --> X["Inflation gap<br/>--scores"]
```

1. **Normalise.** Text is Unicode-normalised (NFKC), case-folded and split into words. Punctuation, line breaks, markup and full-width characters are ignored, so `"IF A SCREENING TEST is ninety-nine percent accurate…??"` still matches the original.
2. **Index the small side.** Every 13-word window in every benchmark item is hashed and mapped to the items that contain it. A benchmark of 10,000 items fits in a few megabytes.
3. **Stream the big side.** The corpus is read in blocks and never loaded whole. Each block starts with the tail of the previous one, so a passage split across a boundary is still found. Gzip is read on the fly.
4. **Grade.** An item's overlap is the share of its windows seen in the corpus.

| Verdict | Overlap | Meaning |
|---|---|---|
| `clean` | < 20% | No meaningful exposure. Safe to keep. |
| `partial` | 20–80% | Fragments seen (e.g. a quoted half-question). Worth a human look. |
| `contaminated` | ≥ 80% | Effectively present verbatim. Exclude it, or report it separately. |
| `skipped` | – | Fewer than 8 words: too generic to judge fairly. |

The 13-word window follows the decontamination method in the GPT-3 paper (Brown et al., 2020, Appendix C). The overlap-ratio buckets are modelled on the contamination analysis in the Llama 2 paper (Touvron et al., 2023). Items shorter than the window are matched as a single whole-item window, so short questions are still checked.

## Usage

```text
cleanroom BENCHMARK CORPUS [CORPUS ...] [options]

matching
  -n, --ngram N          window size in words (default 13)
  --field NAME           benchmark JSON field(s) to check, repeatable
                         (default: first of text/question/prompt/input/problem/query)
  --id-field NAME        benchmark id field (default: id; falls back to line number)
  --corpus-field NAME    text field in .jsonl corpus files (default: text)
  --min-tokens N         skip items shorter than N words (default 8)
  --clean-below F        overlap under F is clean (default 0.2)
  --dirty-from F         overlap from F is contaminated (default 0.8)

score inflation
  --scores PATH          per-item results (.jsonl or .csv) with id + score
  --score-field NAME     score column (default: correct); true/false, 0/1 or 0–1

output
  --format FMT           text | markdown | json
  --top N                exposed items to list (default 10)
  --write-clean PATH     write clean items to PATH, in the input format
  --fail-over FRAC       exit 1 if the contaminated share exceeds FRAC
```

### Recipes

```bash
# Check a leaked answer key separately from leaked questions
cleanroom bench.jsonl corpus/ --field answer
# (--field question --field answer scores the joined text, so an item only
#  reaches "contaminated" when question and answer appear together)

# Markdown for a model card, eval report or PR comment
cleanroom bench.jsonl corpus/ --scores results.csv --format markdown > CONTAMINATION.md

# Build a decontaminated benchmark and re-evaluate on it
cleanroom bench.jsonl corpus/ --write-clean bench.clean.jsonl

# Stricter matching for short-answer benchmarks
cleanroom bench.jsonl corpus/ -n 8 --dirty-from 0.6

# Machine-readable output for dashboards
cleanroom bench.jsonl corpus/ --format json | jq '.counts'
```

### Gate a pipeline in CI

```yaml
- name: Benchmark contamination check
  run: python -m cleanroom evals/bench.jsonl data/train/ --fail-over 0.02 --format markdown >> "$GITHUB_STEP_SUMMARY"
```

### Input formats

| Input | Accepted |
|---|---|
| Benchmark | `.jsonl` (one object per line) or plain text (one item per line) |
| Corpus | Any text file (`.txt`, `.md`, …), `.jsonl` with a text field, `.gz` versions of either, and directories (walked recursively, hidden files skipped) |
| Scores | `.jsonl` or `.csv` with an id column and a score column |

## Codebase structure

```text
cleanroom/
├── README.md               you are here
├── pyproject.toml          packaging; installs the `cleanroom` command, no dependencies
├── cleanroom/              the library (~450 lines, comments included)
│   ├── __init__.py         version
│   ├── __main__.py         enables `python -m cleanroom`
│   ├── text.py             normalisation + n-gram hashing: the matching rules live here
│   ├── benchmark.py        load benchmark items, build the n-gram → item index
│   ├── corpus.py           stream corpus files as token blocks (txt / jsonl / gz / dirs)
│   ├── scan.py             stream corpus past the index, grade each item, verdict thresholds
│   ├── inflation.py        load per-item scores, compare clean vs. leaked accuracy
│   ├── report.py           render text / markdown / json
│   └── cli.py              argument parsing, wiring, --write-clean, --fail-over
├── examples/               a small, fully original walkthrough dataset
│   ├── benchmark.jsonl     20 science & public-health reasoning questions
│   ├── scores.jsonl        a hypothetical model's per-item correctness
│   └── corpus/             a mock crawl with planted leaks
│       ├── web_crawl.txt         verbatim, re-cased/re-punctuated and partial leaks
│       ├── forum_dump.jsonl      leaks inside JSONL records
│       └── ebook_notes.md.gz     a leak inside a gzipped file
├── docs/
│   ├── report.svg          terminal output (README visual)
│   └── inflation.svg       score-inflation chart (README visual)
└── tests/
    └── test_cleanroom.py   unit + end-to-end tests (stdlib unittest)
```

**Data flow:** `cli` → `benchmark.load` → `benchmark.Index` → `scan.scan` (pulls from `corpus.blocks`, uses `text.tokens` / `text.gram_hashes`) → `inflation.compare` (optional) → `report.*`.

Each module has one job and can be used on its own:

```python
from cleanroom import benchmark
from cleanroom.scan import scan

items = benchmark.load("bench.jsonl", fields=["question", "answer"])
report = scan(benchmark.Index(items, n=13), ["corpus/"])
leaked = [f.id for f in report.findings if f.verdict == "contaminated"]
```

## Performance

Pure Python, single process, streaming:

| Workload | Time | Peak memory |
|---|---|---|
| 1,000-item benchmark × 20 MB corpus (3.2M tokens) | ~2 s | ~27 MB |

That is roughly 1.5M corpus tokens per second on one core. Memory depends on the benchmark size, not the corpus, so corpora far larger than RAM work fine. For web-scale corpora, shard the corpus across processes (`cleanroom bench.jsonl shard_00/ --format json`, one per shard) and merge the JSON.

## Limits, and how to read results

cleanroom catches **textual** leakage: verbatim or lightly reformatted copies. Be honest about what that means:

- **Paraphrases and translations are not caught.** A clean result means "not found verbatim," not "never seen." Treat it as a lower bound on contamination.
- **You need the corpus.** For closed models whose training data is private, cleanroom can't help directly. It *can* check your own fine-tuning data, public pretraining sets, and candidate benchmarks before release.
- **Generic phrasing can cause partial matches.** Formulaic text ("Which of the following best describes…") may overlap by chance. That's why short items are skipped and `partial` is a separate bucket for human review.
- **Small benchmarks give wide intervals.** The report prints 95% intervals. A 40-point gap on 5 items is a red flag worth investigating, not proof.

## Who it's for

- **Independent evaluators and auditors** checking a vendor's claims against public corpora.
- **Benchmark maintainers** checking whether their test set has started appearing online.
- **ML teams** decontaminating fine-tuning data before training, and gating it in CI.
- **Journalists and researchers** who want reproducible evidence, with file and line citations.

## Tests

```bash
cd cleanroom
python -m unittest discover tests
```

The tests cover normalisation, each verdict, reformatted and line-wrapped leaks, JSONL and gzip corpora, short items, leaks split across block boundaries, the bundled example end to end, `--write-clean` and `--fail-over`.

## Roadmap

- MinHash near-duplicate mode to catch light paraphrases
- Multiprocessing across corpus shards
- Built-in loaders for common benchmark formats (multiple choice with options)
- An `--exclude` list for boilerplate phrases that cause false partials

## License

MIT
