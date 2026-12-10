"""Load benchmark items and index their n-grams.

The benchmark is the small side (hundreds to tens of thousands of items),
so it is the side we hold in memory. The corpus is then streamed past it.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

from .text import gram_hashes, tokens

TEXT_FIELDS = ("text", "question", "prompt", "input", "problem", "query")


@dataclass
class Item:
    id: str
    raw: str                       # original line, written back for --write-clean
    text: str                      # text that was checked
    n: int = 0                     # n-gram size used for this item (0 = skipped)
    grams: set[int] = field(default_factory=set)


def load(path: str | Path, fields: list[str] | None = None, id_field: str = "id") -> list[Item]:
    """Read a .jsonl benchmark (one JSON object per line) or a plain-text one
    (one item per line). For JSONL, `fields` are joined to form the checked
    text; by default the first common text field is used."""
    items = []
    with open(path, encoding="utf-8") as f:
        for lineno, raw in enumerate(f, 1):
            raw = raw.rstrip("\n")
            if not raw.strip():
                continue
            try:
                obj = json.loads(raw)
            except json.JSONDecodeError:
                obj = None
            if isinstance(obj, dict):
                keys = fields or [next((k for k in TEXT_FIELDS if k in obj), None)]
                if keys == [None]:
                    raise ValueError(f"{path}:{lineno}: no text field found; pass --field")
                text = " ".join(str(obj.get(k, "")) for k in keys)
                item_id = str(obj.get(id_field, lineno))
            else:
                text, item_id = raw, str(lineno)
            items.append(Item(item_id, raw, text))
    return items


class Index:
    """Maps each benchmark n-gram hash to the items that contain it.

    Items shorter than `n` tokens are indexed as a single whole-item gram
    (so a 9-word question still gets caught), as long as they have at least
    `min_tokens` tokens; shorter ones are too generic to judge and skipped.
    """

    def __init__(self, items: list[Item], n: int = 13, min_tokens: int = 8):
        self.items = items
        self.lookup: dict[int, list[int]] = {}
        self.sizes: set[int] = set()       # every gram length the scanner must try
        for idx, item in enumerate(items):
            toks = tokens(item.text)
            if len(toks) < min_tokens:
                continue
            item.n = min(n, len(toks))
            item.grams = set(gram_hashes(toks, item.n))
            self.sizes.add(item.n)
            for h in item.grams:
                self.lookup.setdefault(h, []).append(idx)
