"""Embed secondlook/rules.json into web/rules.js so the web app works from file://.

Run after editing rules.json:  python scripts/sync_rules.py
(tests/test_engine.py fails if you forget.)
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "secondlook" / "rules.json"
DST = ROOT / "web" / "rules.js"
HEADER = "/* GENERATED from secondlook/rules.json by scripts/sync_rules.py. Do not edit. */\n"


def render():
    rules = json.loads(SRC.read_text(encoding="utf-8"))
    return HEADER + "window.SECONDLOOK_RULES = " + json.dumps(rules, ensure_ascii=False, separators=(",", ":")) + ";\n"


if __name__ == "__main__":
    DST.write_text(render(), encoding="utf-8")
    print(f"wrote {DST.relative_to(ROOT)} ({DST.stat().st_size:,} bytes)")
