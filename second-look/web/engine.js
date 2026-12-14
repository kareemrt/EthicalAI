/* Second Look engine for the browser (and Node, for tests).
 * A line-for-line mirror of secondlook/engine.py + secondlook/links.py.
 * Rules live in rules.json; this file only knows how to apply them. */
(function (root) {
  "use strict";

  const QUOTES = { "‘": "'", "’": "'", "‚": "'", "‛": "'",
                   "“": '"', "”": '"', "„": '"', "‟": '"' };
  const EXCEPT_WINDOW = 25;
  const MAX_EVIDENCE = 3;
  const BASE_TLDS = ["com", "net", "org", "info", "biz", "gov", "edu", "co", "io", "me", "us", "uk", "ly", "to", "app"];
  const TRAILING = ".,;:!?'\"";
  const LEET = { 0: "o", 1: "l", 3: "e", 4: "a", 5: "s", 7: "t" };
  const cache = new Map();

  const rx = (src) => {
    if (!cache.has(src)) cache.set(src, new RegExp(src, "gi"));
    const r = cache.get(src);
    r.lastIndex = 0;
    return r;
  };

  /* ---------- links ---------- */

  function urlPattern(cfg) {
    const tlds = [...new Set(BASE_TLDS.concat(cfg.risky_tlds))].sort((a, b) => b.length - a.length).join("|");
    return rx("(?:https?://|www\\.)[^\\s<>\"'()\\[\\]{}]+" +
              "|\\b(?:[a-z0-9-]+\\.)+(?:" + tlds + ")\\b(?:/[^\\s<>\"'()\\[\\]{}]*)?");
  }

  function* findLinks(text, cfg) {
    for (const m of text.matchAll(urlPattern(cfg))) {
      let url = m[0];
      while (url && TRAILING.includes(url[url.length - 1])) url = url.slice(0, -1);
      yield [url, m.index, m.index + url.length];
    }
  }

  function parseHost(url) {
    const rest = url.replace(/^[a-z][a-z0-9+.-]*:\/\//i, "");
    const authority = rest.split(/[/?#]/)[0];
    const hasUserinfo = authority.includes("@");
    let host = authority.slice(authority.lastIndexOf("@") + 1);
    host = host.replace(/:\d+$/, "").toLowerCase().replace(/\.+$/, "");
    return [host, hasUserinfo];
  }

  const isOfficial = (host, domains) => domains.some((d) => host === d || host.endsWith("." + d));

  function imitatedBrand(host, brands) {
    if (isOfficial(host, Object.values(brands).flat())) return null;
    const norm = host.replace(/[013457]/g, (c) => LEET[c]).split("rn").join("m").split("vv").join("w");
    const tokens = norm.split(/[.-]/);
    for (const brand of Object.keys(brands)) {
      for (const tok of tokens) {
        if (tok === brand || (brand.length >= 5 && tok.startsWith(brand))) return brand;
      }
    }
    return null;
  }

  function checkLink(url, cfg) {
    const [host, hasUserinfo] = parseHost(url);
    const hits = [];
    if (imitatedBrand(host, cfg.brands)) hits.push("link_lookalike");
    if (/[^\x00-\x7f]/.test(host) || host.split(".").some((l) => l.startsWith("xn--"))) hits.push("link_punycode");
    if (/^\d{1,3}(?:\.\d{1,3}){3}$/.test(host)) hits.push("link_ip");
    if (hasUserinfo) hits.push("link_userinfo");
    const bare = host.startsWith("www.") ? host.slice(4) : host;
    if (cfg.shorteners.includes(bare)) hits.push("link_shortener");
    if (cfg.risky_tlds.includes(host.split(".").pop())) hits.push("link_risky_tld");
    return hits;
  }

  /* ---------- engine ---------- */

  function* textHits(text, rule) {
    for (const m of text.matchAll(rx(rule.pattern))) {
      const start = m.index, end = start + m[0].length;
      if (rule.except && rx(rule.except).test(text.slice(Math.max(0, start - EXCEPT_WINDOW), end))) continue;
      yield [start, end];
    }
  }

  const finding = (id, meta, category, cats, spans, text) => ({
    id, category,
    category_label: cats[category].label,
    title: meta.title, weight: meta.weight, why: meta.why, advice: meta.advice,
    evidence: spans.slice(0, MAX_EVIDENCE).map(([s, e]) => ({ text: text.slice(s, e), start: s, end: e })),
  });

  function analyze(text, rules) {
    text = text.replace(/[‘-‟]/g, (c) => QUOTES[c] || c);
    const cats = rules.categories;
    const findings = [];

    for (const rule of rules.rules) {
      const spans = [...textHits(text, rule)];
      if (spans.length) findings.push(finding(rule.id, rule, rule.category, cats, spans, text));
    }

    const linkSpans = {};
    for (const [url, start, end] of findLinks(text, rules.links)) {
      for (const check of checkLink(url, rules.links)) (linkSpans[check] ||= []).push([start, end]);
    }
    for (const [check, meta] of Object.entries(rules.links.checks)) {
      if (linkSpans[check]) findings.push(finding(check, meta, "links", cats, linkSpans[check], text));
    }

    const categories = [...new Set(findings.map((f) => f.category))].sort();
    const combo = categories.length >= rules.combo.min_categories;
    const score = findings.reduce((s, f) => s + f.weight, 0) + (combo ? rules.combo.bonus : 0);
    const t = rules.thresholds;
    const level = score >= t.high ? "high" : score >= t.caution ? "caution" : "low";
    findings.sort((a, b) => b.weight - a.weight || (a.id < b.id ? -1 : 1));

    return { level, score, verdict: rules.levels[level], combo: combo ? rules.combo.why : null, categories, findings };
  }

  const api = { analyze, checkLink, parseHost, imitatedBrand };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.SecondLook = api;
})(this);
