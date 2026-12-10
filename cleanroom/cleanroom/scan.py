"""Stream the corpus past the benchmark index and grade every item."""

import time
from dataclasses import dataclass, field

from . import corpus
from .benchmark import Index
from .text import gram_hashes, tokens

# Default verdict thresholds on the share of an item's n-grams seen in the
# corpus. Modelled on the token-overlap buckets used in published LLM
# contamination studies: under 20% is noise, 80%+ means the item is
# effectively present verbatim.
CLEAN_BELOW = 0.2
DIRTY_FROM = 0.8


@dataclass
class Finding:
    id: str
    overlap: float          # share of the item's n-grams found in the corpus
    verdict: str            # clean | partial | contaminated | skipped
    where: str | None       # first corpus location with a match
    text: str


@dataclass
class Report:
    findings: list[Finding]
    n: int
    files: int = 0
    tokens: int = 0
    seconds: float = 0.0
    counts: dict = field(default_factory=dict)


def verdict(overlap: float, clean_below=CLEAN_BELOW, dirty_from=DIRTY_FROM) -> str:
    if overlap >= dirty_from:
        return "contaminated"
    return "partial" if overlap >= clean_below else "clean"


def scan(index: Index, paths: list[str], text_field="text",
         clean_below=CLEAN_BELOW, dirty_from=DIRTY_FROM, n=13) -> Report:
    t0 = time.perf_counter()
    seen = [set() for _ in index.items]     # matched gram hashes per item
    where: list[str | None] = [None] * len(index.items)
    overlap_tokens = max(index.sizes, default=1) - 1
    nfiles = ntokens = 0

    for path in corpus.files(paths):
        nfiles += 1
        for toks, locate in corpus.blocks(path, tokens, overlap_tokens, text_field):
            ntokens += len(toks)
            for k in index.sizes:
                for pos, h in enumerate(gram_hashes(toks, k)):
                    hit = index.lookup.get(h)
                    if hit:
                        for i in hit:
                            seen[i].add(h)
                            if where[i] is None:
                                where[i] = locate(pos)

    findings = []
    for i, item in enumerate(index.items):
        if not item.grams:
            findings.append(Finding(item.id, 0.0, "skipped", None, item.text))
            continue
        ov = len(seen[i]) / len(item.grams)
        findings.append(Finding(item.id, ov, verdict(ov, clean_below, dirty_from), where[i], item.text))

    counts = {v: sum(f.verdict == v for f in findings)
              for v in ("clean", "partial", "contaminated", "skipped")}
    return Report(findings, n, nfiles, ntokens, time.perf_counter() - t0, counts)
