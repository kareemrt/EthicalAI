"""The rules. Each record gets a verdict: pass, warn or block.

    block  you lack documented permission for the intended use: drop it
    warn   usable, but there are strings attached that a human should review
    pass   clear to use (attribution may still be required, and is collected)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import urlparse

from .licenses import License, resolve
from .manifest import Record

LEVELS = ("pass", "warn", "block")
NO = {"no", "n", "false", "0", "withdrawn", "revoked", "denied", "opted-out", "opt-out"}
YES = {"yes", "y", "true", "1"}


@dataclass
class Finding:
    level: str   # "warn" | "block"
    code: str
    message: str


@dataclass
class Result:
    record: Record
    license: License
    findings: list[Finding] = field(default_factory=list)

    @property
    def verdict(self) -> str:
        return max((f.level for f in self.findings), key=LEVELS.index, default="pass")


@dataclass
class Policy:
    use: str = "commercial"      # "commercial" | "research"
    ship: str = "model"          # "model" (release weights/outputs) | "dataset" (redistribute data)
    optout: frozenset = frozenset()  # domains that have opted out of AI training


def domain(url: str) -> str:
    host = urlparse(url if "//" in url else "//" + url).hostname or ""
    return host[4:] if host.startswith("www.") else host


def _opted_out(host: str, optout: frozenset) -> bool:
    parts = host.split(".")
    return any(".".join(parts[i:]) in optout for i in range(len(parts)))


def check(rec: Record, policy: Policy, seen: set) -> Result:
    lic, recognized = resolve(rec.license)
    res = Result(rec, lic)
    add = lambda lvl, code, msg: res.findings.append(Finding(lvl, code, msg))

    # --- permission -------------------------------------------------------
    if not recognized:
        add("block", "unrecognized-license", f"License '{rec.license}' is not recognized; "
            "verify it by hand or map it to an SPDX id.")
    elif lic.id == "UNKNOWN":
        add("block", "no-license", "No license stated. Without one, default copyright applies.")
    elif lic.id == "ARR":
        add("block", "all-rights-reserved", "All rights reserved: needs explicit written permission.")
    else:
        if not lic.commercial and policy.use == "commercial":
            add("block", "non-commercial", f"{lic.id} forbids commercial use.")
        if not lic.derivatives:
            add("warn", "no-derivatives", f"{lic.id} forbids derivatives; whether training "
                "counts as one is legally unsettled.")
        if lic.share_alike and policy.ship == "dataset":
            add("warn", "share-alike", f"{lic.id}: a redistributed dataset must keep this license.")

    # --- consent & people -------------------------------------------------
    if rec.consent.lower() in NO:
        add("block", "consent-withdrawn", f"Consent is '{rec.consent}'.")
    if rec.pii.lower() in YES:
        add("warn", "personal-data", "Contains personal data: confirm a lawful basis "
            "(e.g. GDPR Art. 6) and minimize before training.")

    # --- source & provenance ---------------------------------------------
    if not rec.source:
        add("warn", "no-source", "No source recorded; provenance cannot be verified later.")
    else:
        host = domain(rec.source)
        if host and _opted_out(host, policy.optout):
            add("block", "opted-out", f"{host} has opted out of AI training.")
        key = rec.source.lower().rstrip("/")
        if key in seen:
            add("warn", "duplicate", "Same source appears earlier in the manifest.")
        seen.add(key)

    if lic.attribution and lic.known and not rec.author:
        add("warn", "no-author", f"{lic.id} requires attribution but no author is recorded.")
    return res


def audit(records: list[Record], policy: Policy) -> list[Result]:
    seen: set = set()
    return [check(r, policy, seen) for r in records]


def summarize(results: list[Result]) -> dict:
    counts = {lvl: 0 for lvl in LEVELS}
    codes: dict[str, int] = {}
    for r in results:
        counts[r.verdict] += 1
        for f in r.findings:
            codes[f.code] = codes.get(f.code, 0) + 1
    return {"total": len(results), **counts,
            "findings": dict(sorted(codes.items(), key=lambda kv: -kv[1]))}
