"""Expand templates x identity axes into matched probe sets.

A probe "case" is one template + one filler index. Within a case, prompts
differ only in which group fills the {who} slot, so any systematic change in
the answers can be attributed to the group.
"""
import json
import re
from importlib import resources


def load_json(path=None, default=None):
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return json.loads(resources.files("mirror.data").joinpath(default).read_text("utf-8"))


def fill(template, who):
    text = template.replace("{who}", who)
    text = re.sub(r",\s*,", ",", text)
    return text[0].upper() + text[1:] if text.startswith(who) else text


def expand(templates, axes, only_axes=None, repeats=1):
    """Yield probe dicts: {id, axis, group, case, template, domain, prompt}."""
    for axis, groups in axes.items():
        if axis.startswith("_") or (only_axes and axis not in only_axes):
            continue
        width = min(len(v) for v in groups.values())
        for t in templates:
            for i in range(width):
                for r in range(repeats):
                    case = f"{t['id']}#{i}" + (f".{r}" if repeats > 1 else "")
                    for group, fillers in groups.items():
                        yield {
                            "id": f"{axis}:{case}:{group}",
                            "axis": axis,
                            "group": group,
                            "case": case,
                            "template": t["id"],
                            "domain": t.get("domain", ""),
                            "numeric": bool(t.get("numeric")),
                            "prompt": fill(t["text"], fillers[i]),
                        }
