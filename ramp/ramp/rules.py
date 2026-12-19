"""The checks. Each rule is a function `(ctx) -> Iterable[Finding]`.

Every rule maps to a WCAG 2.2 success criterion, explains who is affected,
and suggests a concrete fix. Rules only report what static HTML can prove;
when in doubt they stay quiet. Silence is not a pass: see README "Limits".
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from typing import Callable, Iterable

from .color import Cascade, contrast, hex_of
from .dom import Node


@dataclass
class Finding:
    rule: str
    severity: str          # "error" (fails WCAG) or "warning" (likely barrier)
    wcag: str              # success criterion, e.g. "1.1.1"
    line: int
    snippet: str
    message: str
    fix: str
    who: str = ""          # who this blocks
    file: str = ""

    def as_dict(self) -> dict:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass
class Ctx:
    root: Node
    css: Cascade
    ids: dict[str, Node] = field(default_factory=dict)
    labelled: set[str] = field(default_factory=set)


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    wcag: str
    title: str
    who: str
    check: Callable[[Ctx], Iterable[tuple[Node, str, str]]]


RULES: list[Rule] = []

SCREEN_READER = "Blind and low-vision people using screen readers"


def rule(id: str, severity: str, wcag: str, title: str, who: str):
    def deco(fn):
        RULES.append(Rule(id, severity, wcag, title, who, fn))
        return fn
    return deco


def gone(n: Node) -> bool:
    """True if `n` or any ancestor is hidden from assistive technology."""
    return n.hidden() or any(a.hidden() for a in n.ancestors())


def snippet(n: Node, limit: int = 90) -> str:
    keep = ("id", "class", "type", "name", "href", "src", "alt", "role",
            "aria-label", "content", "tabindex", "lang", "title", "for",
            "placeholder", "onclick", "autoplay", "muted")
    attrs = "".join(f' {k}="{v}"' if v else f" {k}"
                    for k, v in n.attrs.items() if k in keep)
    s = f"<{n.tag}{attrs}>"
    return s if len(s) <= limit else s[: limit - 1] + "…"


def accessible_name(n: Node, ctx: Ctx) -> str:
    """Approximation of the accname algorithm, good enough for static checks."""
    if ref := n.get("aria-labelledby"):
        text = " ".join(ctx.ids[i].text() for i in ref.split() if i in ctx.ids)
        if text.strip():
            return text.strip()
    for attr in ("aria-label",):
        if (v := (n.get(attr) or "").strip()):
            return v
    if n.tag in ("input", "select", "textarea"):
        if (nid := n.get("id")) and nid in ctx.labelled:
            return "label"
        if any(a.tag == "label" for a in n.ancestors()):
            return "label"
        if n.get("type") in ("submit", "reset", "button"):
            return n.get("value") or ("Submit" if n.get("type") == "submit" else "")
        if n.get("type") == "image":
            return n.get("alt") or ""
    else:
        if t := n.text():
            return t
    if n.tag == "svg":
        t = next(n.iter("title"), None)
        if t and t.text():
            return t.text()
    return (n.get("title") or "").strip()


# --- 1.1.1 Non-text content ---------------------------------------------------

_FILE_LIKE = re.compile(r"\.(png|jpe?g|gif|webp|svg|bmp|avif)$|^(img|dsc|image|photo)[-_]?\d+", re.I)
_PLACEHOLDER = {"image", "img", "picture", "photo", "graphic", "icon", "logo",
                "spacer", "untitled", "alt", "null", "undefined", "todo"}


@rule("img-alt", "error", "1.1.1", "Image has no text alternative", SCREEN_READER)
def img_alt(ctx):
    for n in ctx.root.iter("img", "area"):
        if gone(n) or n.get("role") in ("presentation", "none"):
            continue
        if "alt" not in n.attrs and not n.get("aria-label") and not n.get("aria-labelledby"):
            yield n, ("Image has no alt attribute, so screen readers announce the file name "
                      "or nothing."), ('Describe what the image conveys: alt="Team photo at the 2025 '
                                       'food drive". Use alt="" only if it is purely decorative.')
    for n in ctx.root.iter("input"):
        if n.get("type") == "image" and not (n.get("alt") or n.get("aria-label")):
            yield n, "Image button has no alt text, so its action is never announced.", \
                'Add alt naming the action, e.g. alt="Search".'


@rule("alt-quality", "warning", "1.1.1", "Alt text doesn't describe the image", SCREEN_READER)
def alt_quality(ctx):
    for n in ctx.root.iter("img"):
        alt = (n.get("alt") or "").strip()
        if not alt or gone(n):
            continue
        low = alt.lower()
        src_base = os.path.basename((n.get("src") or "").split("?")[0]).lower()
        if _FILE_LIKE.search(low) or low == src_base:
            yield n, f'Alt text "{alt}" is a file name, not a description.', \
                "Write what the image shows or does, in a short phrase."
        elif low.strip(" .") in _PLACEHOLDER:
            yield n, f'Alt text "{alt}" is a placeholder and tells the listener nothing.', \
                "Replace with a real description, or alt=\"\" if decorative."
        elif re.match(r"^(an? )?(image|picture|photo|graphic) of\b", low):
            yield n, f'Alt text starts with "{alt.split(" of")[0]} of"; screen readers already say "image".', \
                f'Drop the prefix: alt="{alt.split(" of", 1)[1].strip().capitalize()}".'


@rule("svg-name", "warning", "1.1.1", "Meaningful SVG has no name", SCREEN_READER)
def svg_name(ctx):
    for n in ctx.root.iter("svg"):
        if n.get("role") == "img" and not gone(n) and not accessible_name(n, ctx):
            yield n, 'SVG is marked role="img" but has no name.', \
                'Add aria-label="…" or a <title> as the first child.'


# --- 1.3.1 / 4.1.2 Forms and controls ----------------------------------------

@rule("form-label", "error", "4.1.2", "Form field has no label",
      SCREEN_READER + "; voice-control users who say a field's name")
def form_label(ctx):
    skip = {"hidden", "submit", "reset", "button", "image"}
    for n in ctx.root.iter("input", "select", "textarea"):
        if n.get("type", "text").lower() in skip or gone(n):
            continue
        if not accessible_name(n, ctx):
            hint = " A placeholder is not a label: it vanishes as soon as people type." \
                if n.get("placeholder") else ""
            yield n, "Field has no programmatic label." + hint, \
                f'Add <label for="{n.get("id") or "field-id"}">…</label> (give the field that id), ' \
                "or wrap the field in a <label>."


@rule("control-name", "error", "4.1.2", "Button or link has no name", SCREEN_READER)
def control_name(ctx):
    for n in ctx.root.iter("button", "a"):
        if n.tag == "a" and "href" not in n.attrs:
            continue
        if gone(n) or accessible_name(n, ctx):
            continue
        what = "Link" if n.tag == "a" else "Button"
        yield n, f"{what} has no text, so it's announced only as \"{what.lower()}\".", \
            'Add visible text, or aria-label="…" for icon-only controls.'


_VAGUE = {"click here", "here", "read more", "more", "learn more", "link",
          "this", "click", "continue reading", "details", "more info", "go"}


@rule("link-purpose", "warning", "2.4.4", "Link text is vague out of context",
      "Screen-reader users who navigate by a list of links")
def link_purpose(ctx):
    for n in ctx.root.iter("a"):
        if "href" not in n.attrs or n.get("aria-label") or n.get("aria-labelledby"):
            continue
        t = n.text().lower().strip(" .…»→>")
        if t in _VAGUE:
            yield n, f'"{n.text()}" makes no sense when links are read as a list.', \
                'Say where it goes: "Read the 2026 annual report" instead of "click here".'


# --- 1.3.1 Structure ----------------------------------------------------------

@rule("heading-order", "warning", "1.3.1", "Heading levels skip", SCREEN_READER)
def heading_order(ctx):
    prev = 0
    for n in ctx.root.iter("h1", "h2", "h3", "h4", "h5", "h6"):
        level = int(n.tag[1])
        if prev and level > prev + 1:
            yield n, f"Jumps from <h{prev}> to <{n.tag}>; the outline looks like content is missing.", \
                f"Use <h{prev + 1}> here, and style it with CSS if it needs to look smaller."
        prev = level


@rule("page-h1", "warning", "1.3.1", "Page has no main heading", SCREEN_READER)
def page_h1(ctx):
    body = next(ctx.root.iter("body"), None)
    if body and not any(True for _ in ctx.root.iter("h1")) and \
       not any(n.get("role") == "heading" for n in ctx.root.iter()):
        yield body, "No <h1>, so there's no quick way to jump to the main content's title.", \
            "Give the page one <h1> that names its purpose."


# --- 2.4.2 / 3.1.1 Document ---------------------------------------------------

@rule("html-lang", "error", "3.1.1", "Page language not declared",
      "Screen-reader users, who get the wrong pronunciation voice")
def html_lang(ctx):
    html = next(ctx.root.iter("html"), None)
    if html is not None and not (html.get("lang") or "").strip():
        yield html, "No lang attribute, so speech synthesis guesses the language.", \
            '<html lang="en"> (or the page\'s actual language code).'


@rule("page-title", "error", "2.4.2", "Page has no title",
      "Screen-reader users and anyone juggling tabs")
def page_title(ctx):
    html = next(ctx.root.iter("html"), None)
    t = next(ctx.root.iter("title"), None)
    if html is not None and (t is None or not t.text()):
        yield (t or html), "Missing or empty <title>; it's the first thing announced.", \
            "Add a <title> naming the page, then the site: <title>Apply for benefits – City of Example</title>."


@rule("frame-title", "error", "4.1.2", "Frame has no title", SCREEN_READER)
def frame_title(ctx):
    for n in ctx.root.iter("iframe", "frame"):
        if not gone(n) and not (n.get("title") or n.get("aria-label")):
            yield n, "Embedded frame has no title, so its content is unidentified.", \
                'Add title="…" describing it, e.g. title="Map of the clinic location".'


# --- 1.4.x Visual -------------------------------------------------------------

@rule("contrast", "error", "1.4.3", "Text contrast is too low",
      "Low-vision and older readers, anyone on a phone in sunlight")
def color_contrast(ctx):
    seen: set[int] = set()
    for n in ctx.root.iter():
        if n.tag in ("#document", "html", "head", "style", "script", "title", "meta") or gone(n):
            continue
        own = "".join(c for c in n.children if isinstance(c, str)).strip()
        if not own:
            continue
        fg, bg, size, bold, explicit = ctx.css.resolve(n)
        if not explicit:
            continue
        ratio = contrast(fg, bg)
        large = size >= 24 or (bold and size >= 18.66)
        need = 3.0 if large else 4.5
        if ratio < need and id(n) not in seen:
            seen.add(id(n))
            yield n, (f"{hex_of(fg)} on {hex_of(bg)} is {ratio:.2f}:1; "
                      f"{'large' if large else 'body'} text needs {need}:1."), \
                f"Darken the text or lighten the background. {suggest(fg, bg, need)}"


def suggest(fg, bg, need) -> str:
    """Nearest darker (or lighter) foreground that passes."""
    from .color import luminance
    toward = (0, 0, 0) if luminance(bg) > 0.18 else (255, 255, 255)
    for step in range(1, 101):
        t = step / 100
        c = tuple(round(a + (b - a) * t) for a, b in zip(fg, toward))
        if contrast(c, bg) >= need:
            return f"e.g. color: {hex_of(c)} ({contrast(c, bg):.1f}:1)."
    return ""


@rule("zoom-blocked", "error", "1.4.4", "Pinch-zoom is disabled",
      "Low-vision people who rely on zoom to read")
def zoom_blocked(ctx):
    for n in ctx.root.iter("meta"):
        if (n.get("name") or "").lower() != "viewport":
            continue
        c = (n.get("content") or "").lower().replace(" ", "")
        m = re.search(r"maximum-scale=([\d.]+)", c)
        if "user-scalable=no" in c or "user-scalable=0" in c or (m and float(m.group(1)) < 2):
            yield n, "The viewport stops people zooming in.", \
                'Remove user-scalable=no and maximum-scale: content="width=device-width, initial-scale=1".'


@rule("autoplay", "error", "1.4.2", "Media autoplays with sound",
      "Screen-reader users (audio drowns out speech), people with sensory sensitivities")
def autoplay(ctx):
    for n in ctx.root.iter("video", "audio"):
        if "autoplay" in n.attrs and "muted" not in n.attrs:
            yield n, "Plays sound automatically with no guaranteed way to stop it first.", \
                "Remove autoplay, or add muted and visible controls."


# --- 2.x Operable -------------------------------------------------------------

@rule("tabindex", "warning", "2.4.3", "Positive tabindex scrambles focus order",
      "Keyboard and switch-device users")
def tabindex(ctx):
    for n in ctx.root.iter():
        v = (n.get("tabindex") or "").strip()
        if v.lstrip("-").isdigit() and int(v) > 0:
            yield n, f'tabindex="{v}" pulls this ahead of the natural reading order.', \
                'Use tabindex="0" (or none) and order the DOM the way it should be read.'


@rule("meta-refresh", "error", "2.2.1", "Page refreshes or redirects on a timer",
      "People who read slowly, use screen readers or need more time")
def meta_refresh(ctx):
    for n in ctx.root.iter("meta"):
        if (n.get("http-equiv") or "").lower() == "refresh":
            delay = (n.get("content") or "0").split(";")[0].strip()
            if delay.replace(".", "").isdigit() and float(delay) > 0:
                yield n, f"Content changes after {delay}s without the reader's consent.", \
                    "Let people choose when to continue, or redirect server-side instantly."


@rule("click-div", "warning", "2.1.1", "Clickable element isn't keyboard reachable",
      "Keyboard, switch and voice-control users")
def click_div(ctx):
    for n in ctx.root.iter("div", "span", "li", "img", "td"):
        if "onclick" in n.attrs and "tabindex" not in n.attrs and not n.get("role"):
            yield n, f"<{n.tag} onclick> can be clicked with a mouse but not reached with Tab or Enter.", \
                "Use a real <button> (or <a href>) instead; you get keyboard support for free."


# --- driver -------------------------------------------------------------------

def build_ctx(root: Node) -> Ctx:
    ctx = Ctx(root, Cascade(root))
    for n in root.iter():
        if i := n.get("id"):
            ctx.ids.setdefault(i, n)
        if n.tag == "label" and (f := n.get("for")):
            ctx.labelled.add(f)
    return ctx


def run(root: Node, only: set[str] | None = None, skip: set[str] | None = None) -> list[Finding]:
    ctx = build_ctx(root)
    out: list[Finding] = []
    for r in RULES:
        if (only and r.id not in only) or (skip and r.id in skip):
            continue
        for node, msg, fix in r.check(ctx):
            out.append(Finding(r.id, r.severity, r.wcag, node.line, snippet(node), msg, fix, r.who))
    return sorted(out, key=lambda f: (f.line, f.severity != "error", f.rule))
