"""A small, forgiving HTML tree built on the standard library.

Gives the rules what they need and nothing more: elements with attributes,
source line numbers, parent links, and visible text.
"""
from __future__ import annotations

import re
from html.parser import HTMLParser

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input",
        "link", "meta", "param", "source", "track", "wbr"}
NO_TEXT = {"script", "style", "template", "noscript"}
# Elements whose open tag implicitly closes an open sibling of the same kind.
AUTO_CLOSE = {"p": {"p"}, "li": {"li"}, "option": {"option"},
              "tr": {"tr"}, "td": {"td", "th"}, "th": {"td", "th"}}
_WS = re.compile(r"\s+")


class Node:
    __slots__ = ("tag", "attrs", "children", "parent", "line")

    def __init__(self, tag: str, attrs: dict, parent: "Node | None", line: int):
        self.tag, self.attrs, self.parent, self.line = tag, attrs, parent, line
        self.children: list["Node | str"] = []

    def get(self, name: str, default: str | None = None) -> str | None:
        return self.attrs.get(name, default)

    def iter(self, *tags: str):
        """Depth-first walk of this node and descendants, optionally filtered."""
        if not tags or self.tag in tags:
            yield self
        for c in self.children:
            if isinstance(c, Node):
                yield from c.iter(*tags)

    def ancestors(self):
        n = self.parent
        while n is not None:
            yield n
            n = n.parent

    def text(self) -> str:
        """Visible text, including alt text of images, whitespace-collapsed."""
        out: list[str] = []

        def walk(n: Node) -> None:
            if n.tag in NO_TEXT or n.hidden():
                return
            if n is not self and (label := (n.get("aria-label") or "").strip()):
                out.append(label)  # a labelled child names its parent
                return
            if n.tag == "img":
                out.append(n.get("alt") or "")
            if n.tag == "input" and n.get("type") in ("submit", "button", "reset"):
                out.append(n.get("value") or "")
            for c in n.children:
                out.append(c) if isinstance(c, str) else walk(c)

        walk(self)
        return _WS.sub(" ", " ".join(out)).strip()

    def hidden(self) -> bool:
        """Removed from the accessibility tree by markup alone."""
        style = (self.get("style") or "").replace(" ", "").lower()
        return ("hidden" in self.attrs or self.get("aria-hidden") == "true"
                or "display:none" in style or "visibility:hidden" in style)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"<{self.tag} line={self.line}>"


class _Builder(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None, 1)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        closes = AUTO_CLOSE.get(tag)
        if closes and self.cur.tag in closes:
            self.cur = self.cur.parent or self.root
        node = Node(tag, {k: (v if v is not None else "") for k, v in attrs},
                    self.cur, self.getpos()[0])
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        node = Node(tag, {k: (v if v is not None else "") for k, v in attrs},
                    self.cur, self.getpos()[0])
        self.cur.children.append(node)

    def handle_endtag(self, tag):
        # Pop to the nearest matching open element; ignore stray end tags.
        for n in [self.cur, *self.cur.ancestors()]:
            if n.tag == tag:
                self.cur = n.parent or self.root
                return

    def handle_data(self, data):
        self.cur.children.append(data)


def parse(html: str) -> Node:
    b = _Builder()
    b.feed(html)
    b.close()
    return b.root
