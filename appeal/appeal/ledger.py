"""A tiny local ledger of requests sent, so response deadlines are not missed.

Stored as readable JSON (default ~/.appeal/ledger.json). Nothing leaves the machine.
"""
from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path

from .rights import due_date, get

DEFAULT = Path(os.environ.get("APPEAL_LEDGER", Path.home() / ".appeal" / "ledger.json"))


def load(path: Path = DEFAULT) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save(entries: list[dict], path: Path = DEFAULT) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entries, indent=2) + "\n", encoding="utf-8")


def add(right_id: str, org: str, sent: date, path: Path = DEFAULT) -> dict:
    right = get(right_id)
    entries = load(path)
    entry = {
        "n": max((e["n"] for e in entries), default=0) + 1,
        "right": right_id,
        "org": org,
        "sent": sent.isoformat(),
        "due": due_date(right, sent).isoformat(),
        "closed": None,
    }
    entries.append(entry)
    save(entries, path)
    return entry


def close(n: int, when: date, path: Path = DEFAULT) -> dict:
    entries = load(path)
    for entry in entries:
        if entry["n"] == n:
            entry["closed"] = when.isoformat()
            save(entries, path)
            return entry
    raise KeyError(f"no request #{n} in {path}")


def status(entry: dict, today: date) -> tuple[str, int]:
    """('closed'|'overdue'|'waiting', days until due; negative when overdue)."""
    days = (date.fromisoformat(entry["due"]) - today).days
    if entry["closed"]:
        return "closed", days
    return ("overdue" if days < 0 else "waiting"), days
