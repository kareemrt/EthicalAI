# witness

**Tamper-evident audit trails for AI decisions, plus a check on whether the "human in the loop" is really looking.**

![python](https://img.shields.io/badge/python-3.9%2B-3776AB)
![dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
![tests](https://img.shields.io/badge/tests-26%20passing-brightgreen)
![license](https://img.shields.io/badge/license-MIT-blue)

When an automated system denies someone a loan, a benefit or a job, two questions matter later:

1. **What exactly did the system decide, and can anyone prove the record wasn't changed afterwards?**
2. **Did a person actually check it, or did they just click "approve"?**

`witness` answers both. It's a single-file, append-only log where every entry is chained to the one before it by a hash, and a short report that measures how real the human review is. It uses only the Python standard library and is under 500 lines of readable code.

<p align="center"><img src="docs/chain.svg" alt="Hash chain: each entry stores the previous entry's hash; editing one breaks verification at that line" width="100%"></p>

---

## Why this matters

Automated decision systems have caused large-scale harm. When they did, the record of what happened was often disputed, incomplete or trusted without question:

- **Robodebt (Australia, 2016–2019).** An automated income-averaging scheme sent hundreds of thousands of debt notices with little human checking. A Royal Commission later found the scheme unlawful.
- **The childcare benefits scandal (Netherlands).** A risk-scoring system wrongly flagged thousands of families for fraud. It contributed to the government resigning in 2021.
- **The Post Office Horizon scandal (UK).** Computer records were presumed correct, and hundreds of sub-postmasters were prosecuted on that basis.

Regulators now require the safeguards these cases lacked. The **EU AI Act** requires high-risk AI systems to keep automatic event logs (Art. 12). It also requires human oversight in which the overseer stays aware of *automation bias*, the tendency to over-rely on the machine's output (Art. 14). **GDPR Art. 22** gives people rights around decisions made solely by automated processing, which in practice means the human involvement has to be meaningful.

A log in a database that admins can edit silently doesn't meet that bar, and neither does a review step that takes three seconds and never disagrees with the model. `witness` makes both problems visible.

## What it does

| | Feature | How |
|---|---|---|
| 🔗 | **Tamper evidence** | Each JSON line stores `prev` (the previous entry's hash) and `hash` (its own). Edits, deletions, insertions and reordering all break the chain, and `verify` names the first bad line. |
| 🔑 | **Keyed hashes** | With a secret key, hashes become HMAC-SHA256. Someone who can edit the file but lacks the key can't rebuild a valid chain. |
| ⚓ | **Anchors** | `witness anchor` prints `seq:hash` for the latest entry. Publish it somewhere you don't control, such as an email to the auditor, a ticket or a git commit. If the tail is later cut off or the whole chain is rebuilt, verification fails. |
| 🔒 | **Sealed fields** | Pass personal data as `sealed={...}` and only a keyed fingerprint is stored. The log stays minimal for GDPR, and `prove` can later show that a given record is exactly what was decided on. |
| 👁️ | **Oversight audit** | For each model: review coverage, override rate and median review time. It flags rubber-stamping, adverse decisions with no review, and single-reviewer bottlenecks. |

<p align="center"><img src="docs/oversight.svg" alt="witness oversight output flagging a rubber-stamped model" width="100%"></p>

## Quick start

```bash
cd witness
pip install -e .          # or skip it and use: python -m witness …
python examples/demo.py   # 300 simulated loan decisions, an audit, then a tampering attempt
```

### 1. Log decisions from your application

```python
import os
from witness import Trail

trail = Trail("decisions.jsonl", key=os.environ["WITNESS_KEY"])

trail.record(
    model="credit-v3",
    decision="deny",
    score=0.31,
    reviewer="ana",            # omit if no human reviewed it
    review_seconds=48,
    overridden=False,
    sealed={"applicant": {"id": 1932, "income": 41000}},  # stored as a fingerprint only
)
```

### 2. Verify, anchor and audit

```bash
export WITNESS_KEY=...                     # never put the key on the command line

witness verify decisions.jsonl             # exit 0 = intact, 1 = tampered
witness anchor decisions.jsonl             # → 300:045c49…  (publish this)
witness verify decisions.jsonl --anchor 300:045c49…

witness oversight decisions.jsonl          # exit 1 if any red flags
witness oversight decisions.jsonl --adverse deny,suspend --json

witness prove decisions.jsonl --seq 104 --field applicant --value '{"id":1932,"income":41000}'
```

All commands return meaningful exit codes, so they fit in CI or a nightly cron job.

## How it works

```mermaid
flowchart LR
    A[Your AI system] -- "trail.record(...)" --> L[(decisions.jsonl<br/>append-only, hash-chained)]
    L -- "witness anchor" --> P[Anchor published<br/>outside your control]
    L --> V{{witness verify}}
    P -. "--anchor" .-> V
    V -->|intact| OK[✔ Evidence you can stand behind]
    V -->|broken| T[✘ First bad line + reason]
    L --> O{{witness oversight}}
    O --> R[Coverage · overrides · review time<br/>⚠ rubber stamps]
```

**An entry** (one line, pretty-printed here):

```json
{
  "seq": 104,
  "ts": "2026-11-29T06:15:48.835+00:00",
  "prev": "41e7…",
  "data": {
    "model": "credit-v3", "decision": "deny", "score": 0.31,
    "reviewer": "ana", "review_seconds": 48, "overridden": false,
    "sealed": { "applicant": "20b8cbad…" }
  },
  "hash": "c90a…"
}
```

`hash = HMAC-SHA256(key, canonical_json(entry without "hash"))`. Canonical JSON uses sorted keys and no whitespace, so the same data always produces the same bytes.

**What `verify` checks on every line:** valid JSON → `seq` is exactly previous + 1 → `prev` equals the previous `hash` → `hash` recomputes correctly → it matches any anchor given for that `seq`. It also warns if a timestamp goes backwards.

**Oversight fields** (all optional, put them in `data`):

| Field | Meaning |
|---|---|
| `model` | Which system made the call |
| `decision` | Its output. Values in `--adverse` (default `deny, reject, decline, flag, terminate, remove`) count as harmful to the subject |
| `reviewer` | Who reviewed it. Missing means no human review |
| `review_seconds` | How long the review took |
| `overridden` | Whether the human changed the outcome |

**Red flags.** The thresholds are constants at the top of [`oversight.py`](witness/oversight.py) so they're easy to find and debate:

- *Rubber-stamp risk:* at least 20 reviews, a median review under 10 s and overrides in under 1 % of reviews.
- *Unreviewed adverse decisions:* any harmful outcome with no reviewer.
- *Single reviewer:* one person reviewed every case (at least 20 reviews).

## What it does and doesn't protect against

| Threat | Without key | With key | With key + published anchor |
|---|:-:|:-:|:-:|
| Editing a past decision | ✅ | ✅ | ✅ |
| Deleting or reordering entries in the middle | ✅ | ✅ | ✅ |
| Editing, then recomputing every hash | ❌ | ✅ | ✅ |
| Deleting the most recent entries | ❌ | ❌ | ✅ |
| A key holder rewriting history | ❌ | ❌ | ✅ |
| Lying at write time (logging something false) | ❌ | ❌ | ❌ |

`witness` shows that a record **wasn't changed after it was written**. It can't show the record was true when written. Keep the key in a secrets manager, away from whoever operates the AI system, and publish anchors regularly (daily is a good default).

## Codebase structure

```
witness/
├── witness/
│   ├── __init__.py     Public API: Trail, verify, seal, matches, analyze
│   ├── chain.py        Hash chain: canonical JSON, HMAC, Trail (append), verify, seal/match
│   ├── oversight.py    Per-model human-oversight metrics and red-flag rules
│   ├── cli.py          `witness` command: verify · anchor · oversight · prove
│   └── __main__.py     Enables `python -m witness`
├── tests/
│   ├── test_chain.py      Edits, deletions, reordering, rehash attacks, truncation, sealing
│   ├── test_oversight.py  Rubber-stamp, adverse, sample-size and edge-case rules
│   └── test_cli.py        End-to-end commands and exit codes
├── examples/
│   └── demo.py         Simulated lender: one model reviewed properly, one rubber-stamped
├── docs/
│   ├── chain.svg       Hash-chain diagram
│   └── oversight.svg   Sample oversight report
└── pyproject.toml      Packaging; installs the `witness` command; no dependencies
```

**Design choices**

- **JSON Lines on disk.** The log is human-readable, greppable and append-friendly, and needs no database. Auditors can read it with any tool.
- **Opening a trail is O(1).** `Trail` reads only the last line, seeking backwards from the end of the file, so appending to a multi-gigabyte log stays instant. `verify` streams line by line in constant memory.
- **Report everything, lead with the first break.** After a break, verification carries on from the stored hash, so you see every independent edit, not just the first one.
- **Plain heuristics, no ML.** A tool that audits automated decisions should be easy to audit itself.

## Run the tests

```bash
python -m unittest discover -s tests -t .
```

## Limitations and next steps

- One writer per file. For several processes, give each its own trail or put a queue in front of `record`.
- `review_seconds` is only as honest as the system reporting it. Record it from the review UI, not by hand.
- Ideas: automatic anchoring to a public transparency log (e.g. Sigstore Rekor or RFC 3161 timestamping), log rotation that carries the head hash into the next file, and an HTML report for non-technical reviewers.

## License

MIT
