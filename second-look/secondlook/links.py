"""Link inspection: find web addresses in a message and flag deceptive ones.

Every check here is mirrored line-for-line in web/engine.js so the CLI and the
browser app always agree. Keep the two in sync (tests/cases.json enforces it).
"""

import re

BASE_TLDS = ["com", "net", "org", "info", "biz", "gov", "edu", "co", "io", "me", "us", "uk", "ly", "to", "app"]
TRAILING = ".,;:!?'\""
LEET = str.maketrans("013457", "oleast")


def url_pattern(cfg):
    """Explicit URLs (http://, www.) plus bare domains with a known ending."""
    tlds = "|".join(sorted(set(BASE_TLDS + cfg["risky_tlds"]), key=len, reverse=True))
    return re.compile(
        r"(?:https?://|www\.)[^\s<>\"'()\[\]{}]+"
        r"|\b(?:[a-z0-9-]+\.)+(?:" + tlds + r")\b(?:/[^\s<>\"'()\[\]{}]*)?",
        re.IGNORECASE,
    )


def find_links(text, cfg):
    """Yield (url, start, end) for each link, with trailing punctuation trimmed."""
    for m in url_pattern(cfg).finditer(text):
        url = m.group(0).rstrip(TRAILING)
        yield url, m.start(), m.start() + len(url)


def parse_host(url):
    """Return (host, has_userinfo) without relying on a URL library."""
    rest = re.sub(r"^[a-z][a-z0-9+.-]*://", "", url, flags=re.IGNORECASE)
    authority = re.split(r"[/?#]", rest, maxsplit=1)[0]
    has_userinfo = "@" in authority
    host = authority.rsplit("@", 1)[-1]
    host = re.sub(r":\d+$", "", host).lower().rstrip(".")
    return host, has_userinfo


def is_official(host, domains):
    return any(host == d or host.endswith("." + d) for d in domains)


def imitated_brand(host, brands):
    """Return the brand a host pretends to be, or None if it is genuine/unrelated."""
    all_official = [d for ds in brands.values() for d in ds]
    if is_official(host, all_official):
        return None
    tokens = re.split(r"[.-]", host.translate(LEET).replace("rn", "m").replace("vv", "w"))
    for brand in brands:
        for tok in tokens:
            if tok == brand or (len(brand) >= 5 and tok.startswith(brand)):
                return brand
    return None


def check_link(url, cfg):
    """Return the list of check ids that apply to one URL."""
    host, has_userinfo = parse_host(url)
    hits = []
    if imitated_brand(host, cfg["brands"]):
        hits.append("link_lookalike")
    if any(ord(c) > 127 for c in host) or any(l.startswith("xn--") for l in host.split(".")):
        hits.append("link_punycode")
    if re.fullmatch(r"\d{1,3}(?:\.\d{1,3}){3}", host):
        hits.append("link_ip")
    if has_userinfo:
        hits.append("link_userinfo")
    bare = host[4:] if host.startswith("www.") else host
    if bare in cfg["shorteners"]:
        hits.append("link_shortener")
    if host.rsplit(".", 1)[-1] in cfg["risky_tlds"]:
        hits.append("link_risky_tld")
    return hits


__all__ = ["find_links", "parse_host", "imitated_brand", "check_link"]
