"""Stream a training corpus as token blocks without loading it into memory.

Supported: .txt / .md / any text file, .jsonl (a text field per line), and
gzip-compressed versions of each (.gz). Directories are walked recursively.
"""

import gzip
import json
from pathlib import Path

BLOCK_LINES = 2000   # lines tokenised at once for plain-text files


def _open(path: Path):
    if path.suffix == ".gz":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, encoding="utf-8", errors="replace")


def files(paths: list[str]):
    for p in map(Path, paths):
        if p.is_dir():
            yield from sorted(f for f in p.rglob("*") if f.is_file() and not f.name.startswith("."))
        else:
            yield p


def blocks(path: Path, tokenize, overlap: int, text_field: str = "text"):
    """Yield (tokens, locate) pairs, where locate(i) names the corpus line
    holding token i (only called on a hit, so it costs nothing otherwise).

    JSONL: one block per record. Text: blocks of BLOCK_LINES lines, each
    prefixed with the last `overlap` tokens of the previous block, so a
    leaked passage split across a block boundary is still found.
    """
    with _open(path) as f:
        if ".jsonl" in path.suffixes:
            for lineno, line in enumerate(f, 1):
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                text = rec.get(text_field, "") if isinstance(rec, dict) else rec
                yield tokenize(str(text)), lambda i, n=lineno: f"{path}:{n}"
            return

        toks: list[str] = []
        lines: list[int] = []          # line number of each token
        for lineno, line in enumerate(f, 1):
            t = tokenize(line)
            toks += t
            lines += [lineno] * len(t)
            if lineno % BLOCK_LINES == 0:
                yield toks, lambda i, ln=lines: f"{path}:{ln[i]}"
                cut = max(0, len(toks) - overlap)
                toks, lines = toks[cut:], lines[cut:]
        if toks:
            yield toks, lambda i, ln=lines: f"{path}:{ln[i]}"
