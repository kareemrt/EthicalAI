"""Build or update the XMP packet that carries an IPTC "Digital Source Type" label.

The label is one URI, for example
  http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia
stored in the `Iptc4xmpExt:DigitalSourceType` property. Google, Meta, Adobe and
others read this property to show "Made with AI" style notices.
"""
from __future__ import annotations

import re
from html import escape

IPTC_NS = "http://iptc.org/std/Iptc4xmpExt/2008-02-29/"
DST_BASE = "http://cv.iptc.org/newscodes/digitalsourcetype/"
DST_PATTERN = re.compile(r"cv\.iptc\.org/newscodes/digitalsourcetype/([A-Za-z]+)")

TEMPLATE = """<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
 <rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
  <rdf:Description rdf:about=""{attrs}/>
 </rdf:RDF>
</x:xmpmeta>
<?xpacket end="w"?>"""


def _attrs(source_type: str, tool: str | None, declare_ns: bool) -> str:
    parts = [f' xmlns:Iptc4xmpExt="{IPTC_NS}"'] if declare_ns else []
    parts.append(f' Iptc4xmpExt:DigitalSourceType="{DST_BASE}{source_type}"')
    if tool:
        parts.append(f' Iptc4xmpExt:AISystemUsed="{escape(tool, quote=True)}"')
    return "".join(parts)


def labelled(existing: str, source_type: str, tool: str | None = None) -> str:
    """Return an XMP packet that declares `source_type`, keeping existing metadata."""
    if DST_PATTERN.search(existing):          # already labelled: swap the value
        return DST_PATTERN.sub(f"cv.iptc.org/newscodes/digitalsourcetype/{source_type}", existing)

    match = re.search(r"<rdf:Description\b[^>]*", existing)
    if not match:                             # no usable packet: start fresh
        return TEMPLATE.format(attrs=_attrs(source_type, tool, True))

    tag = match.group(0)
    if "AISystemUsed" in existing:
        tool = None                           # never overwrite a declared tool
    needs_ns = "xmlns:Iptc4xmpExt" not in tag and "xmlns:Iptc4xmpExt" not in existing[:match.start()]
    insert_at = match.end() - (1 if tag.endswith("/") else 0)
    return existing[:insert_at] + _attrs(source_type, tool, needs_ns) + existing[insert_at:]
