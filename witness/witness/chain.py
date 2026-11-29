"""Hash-chained, append-only decision log.

Every entry is one JSON line. Each line stores the hash of the line before
it (`prev`) and its own hash (`hash`), so changing, deleting or reordering
any past entry breaks every link after it.

    {"seq":1,"ts":"...","prev":"000…","data":{...},"hash":"a3f…"}

With a secret `key`, hashes become HMACs: someone who can edit the file
but does not hold the key cannot rebuild a valid chain after tampering.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


# ── hashing ──────────────────────────────────────────────────────────────

def canonical(obj: Any) -> bytes:
    """Deterministic JSON bytes: same data → same bytes → same hash."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def digest(data: bytes, key: bytes | None = None) -> str:
    if key:
        return hmac.new(key, data, hashlib.sha256).hexdigest()
    return hashlib.sha256(data).hexdigest()


def entry_hash(entry: dict, key: bytes | None = None) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return digest(canonical(body), key)


def seal(value: Any, key: bytes | None = None) -> str:
    """Fingerprint a sensitive value so the log never stores the value itself.

    Later, anyone holding the original value (and key) can prove it is the
    one that was logged — see `matches`. Without a key the fingerprint is a
    plain SHA-256, which is guessable for small inputs; use a key in production.
    """
    return digest(b"seal:" + canonical(value), key)


def _as_key(key: bytes | str | None) -> bytes | None:
    if key is None or key == b"" or key == "":
        return None
    return key.encode("utf-8") if isinstance(key, str) else key


# ── reading ──────────────────────────────────────────────────────────────

def read(path: str | os.PathLike) -> Iterator[tuple[int, dict | None, str]]:
    """Yield (line_number, entry_or_None, raw_line) for every non-blank line."""
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
                yield n, entry if isinstance(entry, dict) else None, line
            except json.JSONDecodeError:
                yield n, None, line


def _last_line(path: Path) -> str | None:
    """Read only the final line of a file by seeking backwards (O(1) on big logs)."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        end = f.tell()
        pos, buf = end, b""
        while pos > 0:
            step = min(4096, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            lines = buf.rstrip(b"\r\n").splitlines()
            if len(lines) > 1 or (pos == 0 and lines):
                return lines[-1].decode("utf-8")
    return None


# ── writing ──────────────────────────────────────────────────────────────

class Trail:
    """Append decisions to a tamper-evident log.

    >>> trail = Trail("decisions.jsonl", key=os.environ["WITNESS_KEY"])
    >>> trail.record(model="credit-v3", decision="deny", reviewer="ana",
    ...              review_seconds=48, overridden=False,
    ...              sealed={"applicant": {"id": 1932, "income": 41000}})
    """

    def __init__(self, path: str | os.PathLike, key: bytes | str | None = None,
                 fsync: bool = False):
        self.path = Path(path)
        self.key = _as_key(key)
        self.fsync = fsync
        self.seq, self.head = 0, GENESIS
        if self.path.exists() and self.path.stat().st_size:
            last = json.loads(_last_line(self.path) or "{}")
            self.seq, self.head = int(last["seq"]), str(last["hash"])

    def record(self, sealed: dict[str, Any] | None = None, **data: Any) -> dict:
        """Append one entry. `sealed` values are stored as fingerprints only."""
        if sealed:
            data["sealed"] = {name: seal(v, self.key) for name, v in sealed.items()}
        entry = {
            "seq": self.seq + 1,
            "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "prev": self.head,
            "data": data,
        }
        entry["hash"] = entry_hash(entry, self.key)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
            if self.fsync:
                f.flush()
                os.fsync(f.fileno())
        self.seq, self.head = entry["seq"], entry["hash"]
        return entry

    @property
    def anchor(self) -> str:
        """`seq:hash` of the latest entry. Publish it somewhere you don't control."""
        return f"{self.seq}:{self.head}"


def matches(entry: dict, name: str, value: Any, key: bytes | str | None = None) -> bool:
    """True if `value` is exactly what was sealed under `name` in `entry`."""
    stored = entry.get("data", {}).get("sealed", {}).get(name)
    return stored is not None and hmac.compare_digest(stored, seal(value, _as_key(key)))


# ── verifying ────────────────────────────────────────────────────────────

@dataclass
class Problem:
    line: int
    seq: int | None
    reason: str

    def __str__(self) -> str:
        where = f"line {self.line}" + (f" (seq {self.seq})" if self.seq is not None else "")
        return f"{where}: {self.reason}"


@dataclass
class Report:
    entries: int = 0
    head: str = GENESIS
    seq: int = 0
    problems: list[Problem] = field(default_factory=list)
    warnings: list[Problem] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.problems

    @property
    def anchor(self) -> str:
        return f"{self.seq}:{self.head}"


def parse_anchor(anchor: str) -> tuple[int, str]:
    seq, _, h = anchor.partition(":")
    if not seq.isdigit() or len(h) != 64:
        raise ValueError(f"anchor must look like '<seq>:<64 hex chars>', got {anchor!r}")
    return int(seq), h.lower()


def verify(path: str | os.PathLike, key: bytes | str | None = None,
           anchors: list[str] = ()) -> Report:
    """Walk the whole chain and report every break.

    Checks, per entry: valid JSON, consecutive `seq`, `prev` equals the
    previous hash, stored `hash` matches the recomputed one. Each anchor
    (`seq:hash` recorded elsewhere) must still be present and unchanged —
    this catches a rewritten chain or a truncated tail.
    """
    key = _as_key(key)
    want = dict(parse_anchor(a) for a in anchors)
    rep = Report()
    prev_hash, prev_seq, prev_ts = GENESIS, 0, ""

    for n, entry, _ in read(path):
        rep.entries += 1
        if entry is None or not {"seq", "prev", "hash"} <= entry.keys():
            rep.problems.append(Problem(n, None, "not a valid log entry"))
            continue
        seq = entry["seq"]
        if seq != prev_seq + 1:
            gap = "missing" if isinstance(seq, int) and seq > prev_seq + 1 else "out of order"
            rep.problems.append(Problem(n, seq, f"expected seq {prev_seq + 1} — entries {gap}"))
        if entry["prev"] != prev_hash:
            rep.problems.append(Problem(n, seq, "broken link: `prev` does not match the entry before it"))
        if entry["hash"] != entry_hash(entry, key):
            rep.problems.append(Problem(n, seq, "contents changed after writing (hash mismatch)"))
        if seq in want and want.pop(seq) != entry["hash"]:
            rep.problems.append(Problem(n, seq, "differs from published anchor — chain was rewritten"))
        ts = str(entry.get("ts", ""))
        if ts and prev_ts and ts < prev_ts:
            rep.warnings.append(Problem(n, seq, "timestamp earlier than previous entry"))
        prev_hash, prev_seq, prev_ts = entry["hash"], seq if isinstance(seq, int) else prev_seq, ts or prev_ts

    for seq in sorted(want):
        rep.problems.append(Problem(rep.entries, seq, "anchored entry is gone — log was truncated"))
    rep.head, rep.seq = prev_hash, prev_seq
    return rep
