"""License knowledge base: turn messy license strings into known terms.

Every license is reduced to the four questions that matter for AI training data:
may I use it commercially, may I make derivatives, must I credit the author,
and must I share alike? Creative Commons strings are parsed by their elements
(BY / NC / ND / SA) so any version or spelling resolves without a lookup table.
"""

from __future__ import annotations

import re
from functools import lru_cache
from dataclasses import dataclass


@dataclass(frozen=True)
class License:
    id: str
    name: str
    commercial: bool          # commercial use allowed
    derivatives: bool         # adaptations / derived works allowed
    attribution: bool         # author must be credited
    share_alike: bool = False # redistributions must keep the same license
    known: bool = True        # False -> we have no documented permission


def _lic(id, name, c, d, a, sa=False, known=True):
    return License(id, name, c, d, a, sa, known)


KNOWN = {l.id: l for l in [
    _lic("CC0-1.0",      "Creative Commons Zero",        True,  True,  False),
    _lic("PDM",          "Public Domain",                True,  True,  False),
    _lic("MIT",          "MIT License",                  True,  True,  True),
    _lic("Apache-2.0",   "Apache License 2.0",           True,  True,  True),
    _lic("BSD-2-Clause", "BSD 2-Clause",                 True,  True,  True),
    _lic("BSD-3-Clause", "BSD 3-Clause",                 True,  True,  True),
    _lic("GPL-3.0",      "GNU GPL v3",                   True,  True,  True, sa=True),
    _lic("ODbL-1.0",     "Open Database License",        True,  True,  True, sa=True),
    _lic("ODC-By-1.0",   "Open Data Commons Attribution", True, True,  True),
    _lic("ARR",          "All rights reserved",          False, False, True, known=False),
    _lic("UNKNOWN",      "No license stated",            False, False, False, known=False),
]}

# normalized spelling -> license id
ALIASES = {
    "cc0": "CC0-1.0", "cc0-1.0": "CC0-1.0", "cc-zero": "CC0-1.0", "cc-0": "CC0-1.0",
    "public-domain": "PDM", "pd": "PDM", "pdm": "PDM", "public-domain-mark": "PDM",
    "mit": "MIT", "mit-license": "MIT", "expat": "MIT",
    "apache": "Apache-2.0", "apache-2": "Apache-2.0", "apache-2.0": "Apache-2.0",
    "apache-license-2.0": "Apache-2.0", "apache2": "Apache-2.0",
    "bsd": "BSD-3-Clause", "bsd-3": "BSD-3-Clause", "bsd-3-clause": "BSD-3-Clause",
    "bsd-2": "BSD-2-Clause", "bsd-2-clause": "BSD-2-Clause",
    "gpl": "GPL-3.0", "gpl-3": "GPL-3.0", "gpl-3.0": "GPL-3.0", "gplv3": "GPL-3.0",
    "odbl": "ODbL-1.0", "odbl-1.0": "ODbL-1.0",
    "odc-by": "ODC-By-1.0", "odc-by-1.0": "ODC-By-1.0",
    "all-rights-reserved": "ARR", "arr": "ARR", "copyright": "ARR",
    "proprietary": "ARR", "(c)": "ARR", "©": "ARR",
    "": "UNKNOWN", "unknown": "UNKNOWN", "none": "UNKNOWN", "n/a": "UNKNOWN",
    "na": "UNKNOWN", "unspecified": "UNKNOWN", "?": "UNKNOWN", "-": "UNKNOWN",
}

_CC = re.compile(r"\bcc\b|creative[\s_-]*commons")


def _slug(text: str) -> str:
    return re.sub(r"[\s_]+", "-", text.strip().lower())


def _parse_cc(text: str) -> License:
    words = set(re.split(r"[^a-z0-9]+", text))
    flat = re.sub(r"[^a-z]", "", text)
    nc = "nc" in words or "noncommercial" in flat
    nd = "nd" in words or "noderiv" in flat
    sa = "sa" in words or "sharealike" in flat
    m = re.search(r"\d\.\d", text)
    ver = m.group(0) if m else "4.0"
    parts = ["BY"] + (["NC"] if nc else []) + (["ND"] if nd else []) + (["SA"] if sa else [])
    lid = "CC-" + "-".join(parts) + "-" + ver
    return License(lid, f"Creative Commons {' '.join(parts)} {ver}",
                   commercial=not nc, derivatives=not nd, attribution=True, share_alike=sa)


@lru_cache(maxsize=4096)
def resolve(raw: str | None) -> tuple[License, bool]:
    """Return (license, recognized). Unrecognized strings resolve to UNKNOWN."""
    text = (raw or "").strip()
    slug = _slug(text)
    if slug in ALIASES:
        return KNOWN[ALIASES[slug]], True
    for lid in KNOWN:                      # exact SPDX id, any case
        if slug == lid.lower():
            return KNOWN[lid], True
    low = text.lower()
    if _CC.search(low) and "cc0" not in low and "zero" not in low:
        return _parse_cc(low), True
    return KNOWN["UNKNOWN"], False
