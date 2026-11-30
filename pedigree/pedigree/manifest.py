"""Load a dataset manifest (CSV, TSV, JSON or JSONL) into uniform records.

Column names are forgiving: `licence`, `rights` and `license_name` all mean
license; `url`, `link` and `source_url` all mean source; and so on.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass, field
from pathlib import Path

FIELDS = {
    "id":      ("id", "name", "title", "item", "file"),
    "source":  ("source", "url", "source_url", "link", "origin"),
    "license": ("license", "licence", "license_name", "rights", "terms"),
    "author":  ("author", "creator", "owner", "attribution", "credit"),
    "consent": ("consent", "consented", "permission"),
    "pii":     ("pii", "contains_pii", "personal_data", "has_pii"),
}


@dataclass
class Record:
    row: int                     # 1-based position in the manifest
    id: str = ""
    source: str = ""
    license: str = ""
    author: str = ""
    consent: str = ""
    pii: str = ""
    raw: dict = field(default_factory=dict, repr=False)


def _pick(row: dict, names: tuple[str, ...]) -> str:
    lowered = {str(k).strip().lower(): v for k, v in row.items() if k is not None}
    for n in names:
        v = lowered.get(n)
        if v not in (None, ""):
            return str(v).strip()
    return ""


def _rows(path: Path):
    suffix = path.suffix.lower()
    with path.open(encoding="utf-8-sig", newline="") as f:
        if suffix in (".csv", ".tsv"):
            yield from csv.DictReader(f, delimiter="\t" if suffix == ".tsv" else ",")
        elif suffix == ".jsonl":
            for line in f:
                if line.strip():
                    yield json.loads(line)
        elif suffix == ".json":
            data = json.load(f)
            yield from (data if isinstance(data, list) else data.get("records", []))
        else:
            raise ValueError(f"unsupported manifest type '{suffix}' (use csv, tsv, json, jsonl)")


def load(path: str | Path) -> list[Record]:
    path = Path(path)
    records = []
    for i, row in enumerate(_rows(path), start=1):
        rec = Record(row=i, raw=dict(row), **{k: _pick(row, v) for k, v in FIELDS.items()})
        rec.id = rec.id or rec.source or f"row {i}"
        records.append(rec)
    return records
