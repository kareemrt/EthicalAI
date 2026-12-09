"""Decide whether an image is (a) AI-made and (b) honestly labelled as such.

Two kinds of evidence are weighed:

* **Labels** - machine-readable declarations of origin: the IPTC Digital Source
  Type (in XMP or inside a C2PA manifest) and the presence of a C2PA manifest.
* **Traces** - fingerprints generators leave behind: tool names in EXIF/XMP,
  Stable Diffusion "parameters" text, ComfyUI workflow JSON, and so on.

Traces without a label is the gap Disclose exists to catch.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .containers import Metadata
from .xmp import DST_PATTERN

# IPTC Digital Source Type vocabulary (https://cv.iptc.org/newscodes/digitalsourcetype/)
AI_TYPES = {
    "trainedAlgorithmicMedia": "made by generative AI",
    "compositeWithTrainedAlgorithmicMedia": "edited or composited with generative AI",
    "algorithmicMedia": "made purely by an algorithm, no training data",
    "compositeSynthetic": "composite that includes synthetic elements",
}
OTHER_TYPES = {
    "digitalCapture": "captured by a digital camera",
    "computationalCapture": "camera capture with computational processing",
    "negativeFilm": "scanned from negative film",
    "positiveFilm": "scanned from positive film",
    "print": "scanned from a print",
    "humanEdits": "human-edited capture",
    "minorHumanEdits": "capture with minor human edits",
    "compositeCapture": "composite of captures",
    "algorithmicallyEnhanced": "capture enhanced by an algorithm",
    "dataDrivenMedia": "rendered from data (e.g. a chart)",
    "digitalArt": "made by a person with digital tools",
    "virtualRecording": "recording of a virtual scene",
    "screenCapture": "screenshot",
}
SOURCE_TYPES = {**AI_TYPES, **OTHER_TYPES}

# Generator fingerprints: (display name, case-insensitive pattern).
GENERATORS = [
    ("Midjourney", r"midjourney"),
    ("DALL-E", r"dall[\s·-]?e\b"),
    ("OpenAI", r"\bopenai\b|gpt-image"),
    ("Adobe Firefly", r"firefly"),
    ("Stable Diffusion", r"stable[\s_-]?diffusion|\bsdxl\b"),
    ("FLUX", r"\bflux\.1\b|black forest labs"),
    ("Google Imagen/Gemini", r"\bimagen\b|\bgemini\b|synthid"),
    ("NovelAI", r"novelai"),
    ("Leonardo.Ai", r"leonardo\.ai"),
    ("Ideogram", r"ideogram"),
    ("ComfyUI", r"comfyui"),
    ("InvokeAI", r"invokeai"),
    ("Fooocus", r"fooocus"),
    ("Bing Image Creator", r"bing image creator|microsoft designer"),
]
_GENERATOR_RE = [(name, re.compile(p, re.I)) for name, p in GENERATORS]

# Verdicts, from best to worst.
LABELLED = "labelled"        # AI-made and says so
NOT_AI = "declared-not-ai"   # labelled as camera/human work, no AI traces
NO_SIGNAL = "no-signal"      # nothing either way (metadata may have been stripped)
UNLABELLED = "unlabelled"    # AI traces, no AI label
CONFLICT = "conflict"        # label says not-AI, traces say AI
VERDICTS = (LABELLED, NOT_AI, NO_SIGNAL, UNLABELLED, CONFLICT)


@dataclass
class Finding:
    """What Disclose concluded about one file, and why."""
    path: str
    format: str
    verdict: str
    source_type: str | None = None
    c2pa: bool = False
    generators: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)

    @property
    def is_ai(self) -> bool:
        return self.source_type in AI_TYPES or bool(self.generators)


def _traces(meta: Metadata) -> tuple[list[str], list[str]]:
    """Return (generator names, human-readable evidence lines)."""
    found: dict[str, str] = {}

    # Tool-specific text chunks are strong fingerprints on their own.
    params = meta.text.get("parameters", "")
    if "Steps:" in params and "Sampler:" in params:
        found["Stable Diffusion"] = 'PNG text "parameters" holds Stable Diffusion settings'
    for key in ("workflow", "prompt"):
        if meta.text.get(key, "").lstrip().startswith("{"):
            found.setdefault("ComfyUI", f'PNG text "{key}" holds a ComfyUI node graph')
    if "invokeai_metadata" in meta.text or "sd-metadata" in meta.text:
        found.setdefault("InvokeAI", "PNG text holds InvokeAI generation metadata")

    sources = [(f'{k} "{" ".join(v[:60].split())}"', v) for k, v in meta.text.items()]
    sources.append(("XMP", meta.xmp))
    sources.append(("C2PA manifest", meta.c2pa.decode("utf-8", "replace")))
    for name, pattern in _GENERATOR_RE:
        if name in found:
            continue
        for label, text in sources:
            if text and pattern.search(text):
                found[name] = f"{label} mentions {name}"
                break
    return list(found), list(found.values())


def inspect(path: str, meta: Metadata) -> Finding:
    """Turn raw metadata into a verdict with an evidence trail."""
    evidence: list[str] = []

    declared = DST_PATTERN.findall(meta.xmp) + DST_PATTERN.findall(meta.c2pa.decode("latin-1"))
    known = [t for t in declared if t in SOURCE_TYPES]
    source_type = next((t for t in known if t in AI_TYPES), known[0] if known else None)
    if source_type:
        evidence.append(f"Digital Source Type: {source_type} ({SOURCE_TYPES[source_type]})")
    for t in set(declared) - set(known):
        evidence.append(f"Unrecognised Digital Source Type: {t}")

    c2pa = bool(meta.c2pa) or "dcterms:provenance" in meta.xmp
    if meta.c2pa:
        evidence.append("C2PA manifest embedded (signature not verified)")
    elif c2pa:
        evidence.append("XMP points to a remote C2PA manifest")

    generators, trace_lines = _traces(meta)
    evidence += trace_lines

    if source_type in AI_TYPES:
        verdict = LABELLED
    elif generators:
        verdict = CONFLICT if source_type else UNLABELLED
    else:
        verdict = NOT_AI if source_type else NO_SIGNAL
    return Finding(path, meta.format, verdict, source_type, c2pa, generators, evidence)
