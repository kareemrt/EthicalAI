"""Turn a Markdown model card into front matter + heading-delimited sections.

No Markdown or YAML library is needed: model cards are flat enough that a
heading scanner and a tiny top-level YAML reader cover what we check.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
COMMENT = re.compile(r"<!--.*?-->", re.S)
WORD = re.compile(r"[A-Za-z0-9][\w'’-]*")


@dataclass
class Section:
    title: str
    level: int
    line: int          # 1-based line number of the heading
    body: str = ""     # text directly under this heading
    content: str = ""  # body plus all nested sub-sections


@dataclass
class Card:
    text: str
    meta: dict = field(default_factory=dict)
    sections: list = field(default_factory=list)
    source: str = ""


def clean(text: str) -> str:
    """Drop HTML comments (template instructions) and Markdown link targets."""
    text = COMMENT.sub(" ", text)
    return re.sub(r"\]\([^)]*\)", "]", text)


def words(text: str) -> int:
    return len(WORD.findall(text))


def parse(text: str, source: str = "") -> Card:
    meta, body, offset = _front_matter(text)
    sections, buf, in_code = [], [], False
    current = Section("(preamble)", 0, offset + 1)

    for n, line in enumerate(body.splitlines(), start=offset + 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_code = not in_code
        m = None if in_code else HEADING.match(line)
        if m:
            current.body = "\n".join(buf).strip()
            sections.append(current)
            title = re.sub(r"[*_`]|\[([^\]]*)\]\([^)]*\)", r"\1", m.group(2)).strip()
            current, buf = Section(title, len(m.group(1)), n), []
        else:
            buf.append(line)
    current.body = "\n".join(buf).strip()
    sections.append(current)

    # A parent's content includes its children, so "## Uses" + "### Direct Use" works.
    for i, s in enumerate(sections):
        parts = [s.body]
        for child in sections[i + 1:]:
            if s.level and child.level <= s.level:
                break
            if s.level:
                parts.append(child.body)
        s.content = "\n".join(p for p in parts if p)

    sections = [s for s in sections if s.level or s.body]
    return Card(text=text, meta=meta, sections=sections, source=source)


def _front_matter(text: str):
    """Read top-level `key: value` and `key:` + `- item` pairs from YAML front matter."""
    if not text.startswith("---"):
        return {}, text, 0
    lines = text.splitlines()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text, 0

    meta, key = {"_raw": "\n".join(lines[1:end])}, None
    for line in lines[1:end]:
        top = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        item = re.match(r"^\s{0,2}-\s+(.+)$", line)
        if top:
            key, value = top.group(1), top.group(2).strip().strip("'\"")
            meta[key] = value if value else []
        elif item and key and isinstance(meta.get(key), list):
            meta[key].append(item.group(1).strip().strip("'\""))
    return meta, "\n".join(lines[end + 1:]), end + 1
