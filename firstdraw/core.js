/* firstdraw core: tap results in, fix plan out. No DOM, no network.
   Steps marked [3Ts] follow EPA's "3Ts for Reducing Lead in Drinking Water", modules 5 and 6. */
(function (root) {
  "use strict";

  const COLUMNS = ["outlet", "area", "use", "people", "date", "hours", "fix", "first", "flush"];
  const USES = ["drink", "cook", "wash"];
  const FIXES = ["aerator", "fixture", "filter", "pipe"];
  const MIN_HOURS = 8; // [3Ts] water should sit 8 to 18 hours before a first-draw sample

  // ---------- 1. Read ----------

  function csvRows(text) {
    const rows = [];
    let row = [], cell = "", quoted = false;
    const endRow = () => { row.push(cell); rows.push(row); row = []; cell = ""; };
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) {
        if (c !== '"') cell += c;
        else if (text[i + 1] === '"') { cell += '"'; i++; }
        else quoted = false;
      } else if (c === '"') quoted = true;
      else if (c === ",") { row.push(cell); cell = ""; }
      else if (c === "\n") endRow();
      else if (c !== "\r") cell += c;
    }
    if (quoted) throw new Error("A quotation mark is never closed.");
    endRow();
    return rows;
  }

  /* "7.5" -> {ppb: 7.5}, "<1" -> {ppb: 1, below: true}, "" -> null.
     Throws where a guess could hide lead: bare "ND" or "0", and numbers that look like mg/L. */
  function parseLead(text) {
    const s = text.trim().toLowerCase();
    if (!s) return null;
    const m = s.match(/^(<?)\s*(\d+\.?\d*|\.\d+)\s*(ppb|ug\/l|µg\/l|μg\/l|mg\/l|ppm)?$/);
    if (!m) throw new Error(`"${text}" is not a lead result. For "not detected", write the lab's limit, like <1.`);
    const value = Number(m[2]);
    if (value === 0) throw new Error('"0" hides how sensitive the test was. Write the lab\'s limit, like <1.');
    const isMg = m[3] === "mg/l" || m[3] === "ppm";
    if (!m[3] && value < 0.1) throw new Error(`"${text}" looks like mg/L. Write "${text.trim()} mg/L" and it will be converted.`);
    return { ppb: isMg ? Number((value * 1000).toPrecision(6)) : value, below: m[1] === "<" };
  }

  function parseDate(text) {
    const s = text.trim();
    const us = s.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/); // Excel rewrites dates this way
    const iso = us ? `${us[3]}-${us[1].padStart(2, "0")}-${us[2].padStart(2, "0")}` : s;
    const d = new Date(iso + "T00:00:00Z");
    if (!/^\d{4}-\d{2}-\d{2}$/.test(iso) || isNaN(d) || d.toISOString().slice(0, 10) !== iso)
      throw new Error(`"${text}" is not a date. Use YYYY-MM-DD.`);
    return iso;
  }

  function parseCount(text, name) {
    if (!text.trim()) return null;
    const n = Number(text);
    if (!(n >= 0 && isFinite(n))) throw new Error(`"${text}" is not a number of ${name}.`);
    return n;
  }

  function oneOf(text, allowed, name) {
    const s = text.trim().toLowerCase();
    if (!allowed.includes(s)) throw new Error(`${name} "${text}" should be one of: ${allowed.join(", ")}.`);
    return s;
  }

  /* Returns {outlets, errors}. Any error means no plan: skipping a bad row could hide a bad tap. */
  function parse(text) {
    let rows;
    try { rows = csvRows(text.replace(/^\uFEFF/, "")); }
    catch (e) { return { outlets: [], errors: [e.message] }; }

    const head = rows[0].map(h => h.trim().toLowerCase());
    const missing = COLUMNS.filter(c => !head.includes(c));
    if (missing.length) return { outlets: [], errors: [`Missing column: ${missing.join(", ")}.`] };

    const outlets = new Map(), errors = [];
    rows.slice(1).forEach((cells, i) => {
      if (cells.every(c => !c.trim())) return;
      const get = name => cells[head.indexOf(name)] || "";
      try {
        if (cells.length > head.length) throw new Error("More cells than columns. Put quotes around text with commas.");
        const name = get("outlet").trim(), area = get("area").trim();
        if (!name || !area) throw new Error("Outlet and area are both needed.");
        const use = oneOf(get("use"), USES, "Use");
        const people = parseCount(get("people"), "people");
        const visit = {
          date: get("date").trim() ? parseDate(get("date")) : null,
          hours: parseCount(get("hours"), "hours"),
          fix: get("fix").trim() ? oneOf(get("fix"), FIXES, "Fix") : null,
          first: parseLead(get("first")),
          flush: parseLead(get("flush")),
        };
        const used = visit.fix || visit.first || visit.flush;
        if (used && !visit.date) throw new Error("A result or fix needs a date.");

        if (!outlets.has(name)) outlets.set(name, { name, area, use, people, visits: [] });
        const o = outlets.get(name);
        if (o.area !== area || o.use !== use) throw new Error(`${name} has a different area or use on an earlier row.`);
        o.people = people ?? o.people;
        if (used) o.visits.push(visit);
      } catch (e) { errors.push(`Row ${i + 2}: ${e.message}`); }
    });
    if (!outlets.size && !errors.length) errors.push("No outlets yet. Add one row per tap.");
    for (const o of outlets.values()) o.visits.sort((a, b) => a.date.localeCompare(b.date));
    return { outlets: [...outlets.values()], errors };
  }

  // ---------- 2. Judge one outlet ----------

  const isHigh = (r, limit) => !!r && !r.below && r.ppb > limit;
  const isLow = (r, limit) => !!r && r.ppb <= limit; // "<10" cannot prove a limit of 5
  const worst = results => results.filter(Boolean).sort((a, b) => b.ppb - a.ppb || a.below - b.below)[0] || null;

  /* Where is the lead coming from? [3Ts] The first draw holds water from the fixture;
     after 30 seconds the water comes from the pipes behind it. */
  function findSource(first, flush, limit) {
    if (isHigh(flush, limit)) {
      const fixtureAdds = first && !first.below ? first.ppb - flush.ppb : 0;
      return fixtureAdds > limit ? "both" : "pipes";
    }
    return isLow(flush, limit) ? "fixture" : "unknown";
  }

  /* status: high | retest | untested | low.
     A high result stands until a fix is logged AND a valid later sample is low.
     Lead comes loose in bursts, so a lucky low sample proves nothing. */
  function judge(outlet, limit) {
    const { visits } = outlet;
    const lastFix = visits.findLastIndex(v => v.fix);
    const now = visits.slice(Math.max(lastFix, 0));
    const prior = lastFix > 0 ? judge({ ...outlet, visits: visits.slice(0, lastFix) }, limit) : null;
    const fix = lastFix >= 0 ? visits[lastFix].fix : null;
    const first = worst(now.map(v => v.first)), flush = worst(now.map(v => v.flush));
    const wasOff = !!prior && prior.keepOff;
    // A new fixture or clean aerator does nothing about lead in the pipes behind it.
    const pipesHigh = isHigh(flush, limit) ||
      (!!prior && prior.pipesHigh && fix !== "filter" && fix !== "pipe" && !isLow(flush, limit));
    const done = (status, reason, extra) =>
      ({ ...outlet, first, flush, fix, status, reason, source: null, keepOff: false, pipesHigh, ...extra });

    if (now.some(v => isHigh(v.first, limit) || isHigh(v.flush, limit))) {
      const lucky = now.some(v => isLow(v.first, limit)) && isHigh(first, limit);
      return done("high",
        lucky ? "A later sample was low, but no fix was logged, so the high result stands."
          : wasOff ? `Still over the limit after this fix: ${fix}.` : "",
        { source: findSource(first, flush, limit), keepOff: true });
    }
    if (!visits.length) return done("untested", "No result. Neighbouring taps cannot vouch for this one.");
    if (!first) return done("retest",
      fix ? `Fix logged (${fix}), but no first-draw result since.` : "No first-draw result.", { keepOff: wasOff });

    if (!now.every(v => !v.first || isLow(v.first, limit)))
      return done("retest", `The lab could only measure down to ${first.ppb} ppb, which is above the limit.`, { keepOff: wasOff });
    if (!now.some(v => v.first && (v.hours === null || v.hours >= MIN_HOURS)))
      return done("retest", `Water sat under ${MIN_HOURS} hours, so a low result may be too low.`, { keepOff: wasOff });

    if (pipesHigh)
      return done("retest", "The pipes were over the limit before. This fix does not treat them, so take a new flush sample.", { keepOff: true });

    return done("low", fix === "aerator" && prior?.status === "high" ? "Debris in the aerator was the likely source. Keep cleaning it on a schedule."
      : fix === "filter" ? "Relies on the filter. Replace cartridges on schedule." : "");
  }

  // ---------- 3. Advise ----------

  const FILTER = "Fit a filter certified to NSF/ANSI 53 for lead, then retest."; // [3Ts] module 6

  function nextStep({ fix, source }) {
    if (fix === "filter") return "Check that the filter is certified for lead, fitted correctly and in date. Then retest.";
    if (source === "unknown") return "Take a 30-second flush sample to find out if the lead is in the fixture or the pipes.";
    if (source === "pipes") return FILTER + " A new fixture will not help: the lead is in the pipes behind it.";
    if (source === "both") return FILTER + " Replacing only the fixture would leave it over the limit.";
    if (fix === "fixture") return FILTER + " Replacing the fixture was not enough.";
    if (fix === "aerator") return "Replace the fixture, or fit a filter certified to NSF/ANSI 53 for lead. Then retest.";
    return "Clean the aerator and take a new first draw. If still high, replace the fixture or fit a filter.";
  }

  function advise(o) {
    const off = o.use === "wash" ? "Post a sign: hand-washing only, do not drink." : "Turn off or block for drinking and cooking.";
    if (o.status === "high") return { now: off, next: nextStep(o) };
    if (o.status === "retest") return {
      now: o.keepOff ? off : "Not cleared yet.",
      next: "Retest after the water has sat 8 to 18 hours.",
    };
    if (o.status === "untested") return { now: "Not cleared yet.", next: "Take a first-draw sample." };
    return { now: "", next: "" };
  }

  // ---------- 4. Plan the building ----------

  const ORDER = { high: 0, retest: 1, untested: 2, low: 3 };

  function plan(outlets, limit) {
    const judged = outlets.map(o => judge(o, limit));
    const busiest = Math.max(1, ...judged.map(o => o.people || 0));

    // An area is dry when it has drinking taps but none has been cleared.
    const areas = [...new Set(judged.map(o => o.area))].map(name => {
      const here = judged.filter(o => o.area === name), taps = here.filter(o => o.use === "drink");
      const cleared = taps.filter(o => o.status === "low").length;
      return {
        name, taps: taps.length, cleared, dry: taps.length > 0 && cleared === 0,
        sharedPipe: here.filter(o => o.status === "high" && isHigh(o.flush, limit)).map(o => o.name),
      };
    });
    const dry = new Set(areas.filter(a => a.dry).map(a => a.name));

    const list = judged.map(o => ({
      ...o, ...advise(o),
      dry: o.use === "drink" && dry.has(o.area),
      // For ordering only, not a dose. An unknown head count ranks as the busiest tap.
      weight: (o.people ?? busiest) * (o.first ? o.first.ppb : o.flush ? o.flush.ppb : 1),
    })).sort((a, b) =>
      ORDER[a.status] - ORDER[b.status] ||
      (a.use === "wash") - (b.use === "wash") ||
      b.dry - a.dry || b.weight - a.weight || a.name.localeCompare(b.name));

    const flushed = judged.filter(o => o.flush);
    const wholeBuilding = flushed.length >= 3 && new Set(flushed.map(o => o.area)).size >= 2 &&
      flushed.every(o => isHigh(o.flush, limit));
    const count = s => list.filter(o => o.status === s).length;
    return {
      limit, list, areas, wholeBuilding,
      counts: { high: count("high"), retest: count("retest"), untested: count("untested"), low: count("low") },
      noHours: judged.filter(o => o.visits.some(v => v.first && v.hours === null)).length,
    };
  }

  // ---------- 5. Tell families ----------

  const show = r => r ? (r.below ? "<" : "") + r.ppb : "–";

  function letter(p) {
    const { counts: c, limit } = p, names = s => p.list.filter(o => o.status === s);
    const lines = [
      "Dear families and staff,", "",
      `We checked records for ${p.list.length} water taps at [SCHOOL] against a lead limit of ${limit} parts per billion (ppb).`, "",
      `- Over the limit: ${c.high}`, `- Need another test: ${c.retest}`,
      `- Not tested yet: ${c.untested}`, `- At or under the limit: ${c.low}`, "",
    ];
    if (c.high) lines.push("Taps over the limit:",
      ...names("high").map(o => `- ${o.name}, ${o.area}: ${show(worst([o.first, o.flush]))} ppb`), "",
      "[CONFIRM BEFORE SENDING: these taps are off or signed, and what is planned for each.]", "");
    const dry = p.areas.filter(a => a.dry).map(a => a.name);
    if (dry.length) lines.push(`These areas have no cleared drinking tap yet: ${dry.join(", ")}.`,
      "[CONFIRM BEFORE SENDING: where students there can get water.]", "");
    lines.push("No level of lead is known to be safe for children, so a result under the limit does not mean zero risk.",
      "If you are worried about your child, ask their doctor about a blood lead test.", "",
      "Full results: [LINK]", "Questions: [NAME, PHONE, EMAIL]");
    return lines.join("\n");
  }

  const api = { COLUMNS, parse, parseLead, judge, plan, letter, show, isHigh };
  if (typeof module !== "undefined") module.exports = api;
  else root.Firstdraw = api;
})(this);
