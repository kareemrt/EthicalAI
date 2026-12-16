"""Build a single, self-contained HTML page for people who don't use a terminal.

The page embeds the same catalogue and letter template the CLI uses, so the
two can never drift apart. It makes no network requests.
"""
from __future__ import annotations

import json
from pathlib import Path

from .rights import catalogue

TEMPLATE = Path(__file__).parent / "data" / "page.html"


def build() -> str:
    # Escape "</" so catalogue text can never close the <script> element early.
    data = json.dumps(catalogue(), ensure_ascii=False).replace("</", "<\\/")
    return TEMPLATE.read_text(encoding="utf-8").replace("/*RIGHTS*/null", data, 1)
