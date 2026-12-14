"""Second Look analysis engine.

analyze(text) -> report dict. Pure, deterministic, offline. No ML model, no
network: every flag is traceable to one human-readable rule in rules.json.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

from .links import check_link, find_links

RULES_PATH = Path(__file__).with_name("rules.json")
QUOTES = str.maketrans("‘’‚‛“”„‟", "''''\"\"\"\"")
EXCEPT_WINDOW = 25   # chars before a match that are searched for negations
MAX_EVIDENCE = 3     # snippets kept per rule


@lru_cache(maxsize=None)
def load_rules(path=RULES_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@lru_cache(maxsize=256)
def _compile(pattern):
    return re.compile(pattern, re.IGNORECASE)


def _text_hits(text, rule):
    """Spans where a rule fires, skipping negated mentions ('never share your code')."""
    exc = _compile(rule["except"]) if rule.get("except") else None
    for m in _compile(rule["pattern"]).finditer(text):
        if exc and exc.search(text[max(0, m.start() - EXCEPT_WINDOW):m.end()]):
            continue
        yield m.start(), m.end()


def _finding(rule_id, meta, category, cats, spans, text):
    return {
        "id": rule_id,
        "category": category,
        "category_label": cats[category]["label"],
        "title": meta["title"],
        "weight": meta["weight"],
        "why": meta["why"],
        "advice": meta["advice"],
        "evidence": [{"text": text[s:e], "start": s, "end": e} for s, e in spans[:MAX_EVIDENCE]],
    }


def analyze(text, rules=None):
    """Score a message and explain every signal that contributed."""
    rules = rules or load_rules()
    text = text.translate(QUOTES)  # 1:1 char swap, so offsets stay valid
    cats = rules["categories"]
    findings = []

    for rule in rules["rules"]:
        spans = list(_text_hits(text, rule))
        if spans:
            findings.append(_finding(rule["id"], rule, rule["category"], cats, spans, text))

    link_spans = {}
    for url, start, end in find_links(text, rules["links"]):
        for check in check_link(url, rules["links"]):
            link_spans.setdefault(check, []).append((start, end))
    for check, meta in rules["links"]["checks"].items():
        if check in link_spans:
            findings.append(_finding(check, meta, "links", cats, link_spans[check], text))

    categories = sorted({f["category"] for f in findings})
    combo = len(categories) >= rules["combo"]["min_categories"]
    score = sum(f["weight"] for f in findings) + (rules["combo"]["bonus"] if combo else 0)
    t = rules["thresholds"]
    level = "high" if score >= t["high"] else "caution" if score >= t["caution"] else "low"
    findings.sort(key=lambda f: (-f["weight"], f["id"]))

    return {
        "level": level,
        "score": score,
        "verdict": rules["levels"][level],
        "combo": rules["combo"]["why"] if combo else None,
        "categories": categories,
        "findings": findings,
    }
