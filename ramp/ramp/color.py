"""Colour parsing, WCAG contrast maths, and a tiny cascade.

The cascade understands inline `style` attributes and `<style>` rules whose
selectors are a bare tag, `.class`, `#id`, or `tag.class` (comma lists too).
That covers most hand-written and templated pages; anything fancier is
skipped rather than guessed, so contrast findings stay trustworthy.
"""
from __future__ import annotations

import re

from .dom import Node

NAMED = {
    "black": "000000", "white": "ffffff", "red": "ff0000", "green": "008000",
    "blue": "0000ff", "yellow": "ffff00", "orange": "ffa500", "gray": "808080",
    "grey": "808080", "silver": "c0c0c0", "lightgray": "d3d3d3",
    "lightgrey": "d3d3d3", "darkgray": "a9a9a9", "darkgrey": "a9a9a9",
    "gainsboro": "dcdcdc", "whitesmoke": "f5f5f5", "navy": "000080",
    "maroon": "800000", "purple": "800080", "teal": "008080", "olive": "808000",
    "lime": "00ff00", "aqua": "00ffff", "fuchsia": "ff00ff", "pink": "ffc0cb",
    "gold": "ffd700", "beige": "f5f5dc", "ivory": "fffff0",
}
_HEX = re.compile(r"^#([0-9a-f]{3}|[0-9a-f]{6})$")
_RGB = re.compile(r"^rgba?\(\s*([\d.]+)[\s,]+([\d.]+)[\s,]+([\d.]+)\s*(?:[,/]\s*([\d.]+%?))?\s*\)$")
_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")
_SIMPLE = re.compile(r"^([a-z][a-z0-9]*)?(?:\.([\w-]+)|#([\w-]+))?$")

RGB = tuple[int, int, int]


def parse_color(value: str | None) -> RGB | None:
    """'#fff', '#1a2b3c', 'rgb(1,2,3)', 'white' -> (r, g, b). Transparent -> None."""
    if not value:
        return None
    v = value.strip().lower().replace("!important", "").strip()
    if v in NAMED:
        v = "#" + NAMED[v]
    if m := _HEX.match(v):
        h = m.group(1)
        h = "".join(c * 2 for c in h) if len(h) == 3 else h
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if m := _RGB.match(v):
        alpha = m.group(4)
        if alpha and float(alpha.rstrip("%")) / (100 if "%" in alpha else 1) < 1:
            return None  # semi-transparent: can't know the result without layout
        return tuple(min(255, int(float(x))) for x in m.groups()[:3])  # type: ignore
    return None


def luminance(c: RGB) -> float:
    def ch(x: int) -> float:
        s = x / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    r, g, b = c
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a: RGB, b: RGB) -> float:
    """WCAG 2.x contrast ratio, 1.0 to 21.0."""
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hex_of(c: RGB) -> str:
    return "#%02x%02x%02x" % c


def declarations(text: str) -> dict[str, str]:
    out = {}
    for part in text.split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip().lower()] = v.strip()
    return out


class Cascade:
    """Resolves colour, background and font size for any element."""

    def __init__(self, root: Node):
        self.rules: list[tuple[tuple[str | None, str | None, str | None], dict]] = []
        for style in root.iter("style"):
            css = re.sub(r"/\*.*?\*/", "", "".join(c for c in style.children if isinstance(c, str)), flags=re.S)
            css = re.sub(r"@media[^{]*\{((?:[^{}]*\{[^{}]*\})*)\s*\}", "", css)  # skip conditional rules
            for sels, body in _RULE.findall(css):
                decl = declarations(body)
                for sel in sels.split(","):
                    if m := _SIMPLE.match(sel.strip().lower()):
                        self.rules.append((m.groups(), decl))
        self._cache: dict[int, dict] = {}

    def _own(self, n: Node) -> dict:
        if id(n) in self._cache:
            return self._cache[id(n)]
        classes = set((n.get("class") or "").lower().split())
        nid = (n.get("id") or "").lower()
        decl: dict[str, str] = {}
        # Specificity order: tag < class < id < inline.
        for rank in (0, 1, 2):
            for (tag, cls, ident), d in self.rules:
                r = 2 if ident else 1 if cls else 0
                if r == rank and (not tag or tag == n.tag) and \
                   (not cls or cls in classes) and (not ident or ident == nid):
                    decl.update(d)
        decl.update(declarations(n.get("style") or ""))
        if "background" in decl and "background-color" not in decl:
            decl["background-color"] = decl["background"].split()[0]
        self._cache[id(n)] = decl
        return decl

    def resolve(self, n: Node) -> tuple[RGB, RGB, float, bool, bool]:
        """(foreground, background, font px, bold, explicit) for `n`.

        `explicit` is False when neither colour was set anywhere in the
        ancestry, i.e. the browser defaults apply and there's nothing to flag.
        A background image anywhere in between makes the result unknowable,
        reported as explicit=False too.
        """
        fg = bg = None
        size, bold, explicit = 16.0, False, False
        size_set = bold_set = False
        for node in [n, *n.ancestors()]:
            d = self._own(node)
            if fg is None and (c := parse_color(d.get("color"))):
                fg, explicit = c, True
            if bg is None:
                if "url(" in d.get("background", "") or "background-image" in d:
                    return (0, 0, 0), (255, 255, 255), size, bold, False
                if c := parse_color(d.get("background-color")):
                    bg, explicit = c, True
            if not size_set and (px := _px(d.get("font-size"))):
                size, size_set = px, True
            if not bold_set and "font-weight" in d:
                w = d["font-weight"]
                bold, bold_set = w == "bold" or (w.isdigit() and int(w) >= 700), True
            if not bold_set and node.tag in ("b", "strong", "h1", "h2", "h3", "th"):
                bold, bold_set = True, True
        return fg or (0, 0, 0), bg or (255, 255, 255), size, bold, explicit


def _px(v: str | None) -> float | None:
    if not v:
        return None
    m = re.match(r"([\d.]+)(px|pt|rem|em)?", v.strip())
    if not m:
        return None
    n, unit = float(m.group(1)), m.group(2) or "px"
    return n * {"px": 1, "pt": 4 / 3, "rem": 16, "em": 16}[unit]
