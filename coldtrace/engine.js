// Coldtrace engine: a fridge temperature log + a stock list -> what to do with each batch.
// Pure functions, no DOM. Runs in the browser (window.Coldtrace) and in Node (require).
(function (root) {
  "use strict";

  const MIN = 60e3, HOUR = 60 * MIN, DAY = 24 * HOUR;

  // Longest time (days) for a vaccine vial monitor to reach its discard point, as [°C, days].
  // Source: WHO/PQS/E006/IN05 VP.4, tables 1a and 1b. Where WHO says "at least 4 years",
  // we use exactly 4 years, so the estimate errs towards more heat damage.
  const VVM = {
    "VVM0.5": [[37, 0.5], [25, 2], [5, 28]],
    VVM1: [[37, 1], [5, 100]],
    VVM2: [[37, 2], [5, 225]],
    VVM7: [[37, 7], [25, 45], [5, 2 * 365]],
    VVM11: [[37, 11], [25, 71], [5, 2.5 * 365]],
    VVM14: [[37, 14], [25, 90], [5, 3 * 365]],
    VVM30: [[37, 30], [25, 193], [5, 4 * 365]],
    VVM250: [[55, 17], [45, 73], [37, 250], [25, 900]],
  };

  const LIMITS = {
    freezeBelow: 0,      // °C. WHO: check freeze-sensitive stock if below 0 °C "for any length of time"
    coldBelow: 2,        // °C. WHO storage range is +2 to +8 °C
    hotAbove: 8,
    maxGap: 60 * MIN,    // a longer silence counts as "not recorded"
    useFirstAt: 0.25,    // share of heat life used that moves a batch to the front. Our judgement
    plausible: [-50, 70] // °C. Readings outside this are sensor faults, not weather
  };

  // Most serious first. A batch gets the first status that applies, plus every reason.
  const STATUS = {
    stop:   { label: "Do not use",     order: 0 },
    hold:   { label: "Set aside, ask", order: 1 },
    shake:  { label: "Shake test",     order: 2 },
    unsure: { label: "Can't tell",     order: 3 },
    first:  { label: "Use first",      order: 4 },
    keep:   { label: "Keep",           order: 5 },
  };

  // ---------- heat ----------

  // Days to the discard point at a steady temperature. Straight lines on an Arrhenius plot
  // (log time against 1/kelvin) through WHO's points; the end lines carry on past the ends.
  function daysToDiscard(vvm, celsius) {
    const points = VVM[vvm];
    if (!points) throw new Error(`Unknown VVM type: ${vvm}`);
    let i = 0;
    while (i < points.length - 2 && celsius < points[i + 1][0]) i++;
    const [[t1, d1], [t2, d2]] = [points[i], points[i + 1]];
    const inv = (c) => 1 / (c + 273.15);
    const share = (inv(celsius) - inv(t1)) / (inv(t2) - inv(t1));
    return Math.exp(Math.log(d1) + share * (Math.log(d2) - Math.log(d1)));
  }

  // Share of heat life used, 0 to 1 and beyond. Each step counts at its warmer end.
  function heatUsed(vvm, readings) {
    let used = 0;
    for (let i = 1; i < readings.length; i++) {
      const a = readings[i - 1], b = readings[i];
      used += (b.t - a.t) / DAY / daysToDiscard(vvm, Math.max(a.c, b.c));
    }
    return used;
  }

  // ---------- one batch ----------

  function assess(batch, readings, limits = LIMITS) {
    const end = readings[readings.length - 1].t;
    const from = batch.arrived ?? readings[0].t;
    const seen = readings.filter((r) => r.t >= from);
    const found = [];
    const add = (status, why) => found.push({ status, why });

    // Expiry dates run to the end of the printed day.
    if (batch.expires != null && end >= batch.expires + DAY) add("stop", "Past its expiry date.");

    let used = null;
    if (!VVM[batch.vvm]) {
      add("unsure", "No VVM type given, so heat can't be judged.");
    } else if (seen.length) {
      used = (batch.usedBefore || 0) + heatUsed(batch.vvm, seen);
      if (used >= 1) add("hold", "Enough heat to reach the VVM discard point. Look at the VVM.");
      else if (used >= limits.useFirstAt) add("first", "Has used a good part of its heat life.");
    }

    const low = seen.reduce((m, r) => Math.min(m, r.c), Infinity);
    if (!["ok", "shake", "hold"].includes(batch.freeze)) {
      add("unsure", "Freeze rule not given, so freezing can't be judged.");
    } else if (low < limits.freezeBelow && batch.freeze !== "ok") {
      const fell = `Fridge fell to ${low.toFixed(1)} °C.`;
      if (batch.freeze === "shake") add("shake", `${fell} This vaccine can be damaged by freezing.`);
      else add("hold", `${fell} Can be damaged by freezing, and the shake test does not work on it.`);
    }

    const missing = unrecorded(seen, from, end, limits);
    if (missing > 0) add("unsure", `${hours(missing)} not recorded while this batch was in the fridge.`);

    if (!found.length) add("keep", "No harm found in this log.");
    found.sort((a, b) => STATUS[a.status].order - STATUS[b.status].order);
    return { batch, used, status: found[0].status, reasons: found.map((f) => f.why) };
  }

  // Time in gaps longer than maxGap, including any wait before the first reading.
  function unrecorded(seen, from, end, limits) {
    if (!seen.length) return Math.max(end - from, MIN);
    let last = from, total = 0;
    for (const r of seen) {
      if (r.t - last > limits.maxGap) total += r.t - last;
      last = r.t;
    }
    return total;
  }

  // Worst first, then the batch with the least heat life left.
  function assessAll(stock, readings, limits = LIMITS) {
    return stock
      .map((b) => assess(b, readings, limits))
      .sort((a, b) => STATUS[a.status].order - STATUS[b.status].order || (b.used || 0) - (a.used || 0));
  }

  // ---------- the fridge ----------

  // How long the fridge spent in each band. A reading stands until the next one.
  function fridgeSummary(readings, limits = LIMITS) {
    const s = { frozen: 0, cold: 0, good: 0, hot: 0, missing: 0, min: readings[0], max: readings[0] };
    readings.forEach((r, i) => {
      if (r.c < s.min.c) s.min = r;
      if (r.c > s.max.c) s.max = r;
      const next = readings[i + 1];
      if (!next) return;
      const dt = next.t - r.t;
      if (dt > limits.maxGap) s.missing += dt;
      else if (r.c < limits.freezeBelow) s.frozen += dt;
      else if (r.c < limits.coldBelow) s.cold += dt;
      else if (r.c > limits.hotAbove) s.hot += dt;
      else s.good += dt;
    });
    return s;
  }

  // ---------- reading files ----------

  const DATE = /^(\d{4})-(\d\d)-(\d\d)(?:[ T](\d\d):(\d\d)(?::(\d\d)(?:\.\d+)?)?)?$/;

  // Year-first only. "03/04/2026" means two different days, so we refuse to guess.
  function parseTime(text) {
    const m = DATE.exec(text.trim());
    if (!m) return null;
    const [y, mo, d, h, mi, s] = m.slice(1).map((x) => Number(x || 0));
    const t = Date.UTC(y, mo - 1, d, h, mi, s);
    const back = new Date(t);
    const real = back.getUTCMonth() === mo - 1 && back.getUTCDate() === d && h < 24 && mi < 60 && s < 60;
    return real ? t : null;
  }

  function rows(text) {
    const lines = text.replace(/^\uFEFF/, "").split(/\r?\n/).filter((l) => l.trim());
    const count = (s) => lines.filter((l) => l.includes(s)).length;
    const sep = [";", "\t", ","].reduce((best, s) => (count(s) > count(best) ? s : best));
    return lines.map((l) => l.split(sep).map((c) => c.trim().replace(/^"|"$/g, "").trim()));
  }

  // Finds the header row (one cell mentions "time" or "date", another "temp"); skips logger preamble.
  function parseLog(text) {
    const table = rows(text);
    const isTime = (c) => /time|date/i.test(c), isTemp = (c) => /temp|°\s*[cf]/i.test(c);
    const head = table.findIndex((r) => r.some(isTime) && r.some((c) => isTemp(c) && !isTime(c)));
    if (head < 0) throw new Error('No header row found. The log needs a "time" column and a "temp" column.');
    // Some loggers split date and time into two columns, so join them.
    const whenCols = table[head].map((c, i) => (isTime(c) ? i : -1)).filter((i) => i >= 0).slice(0, 2);
    const when = (r) => {
      const [a = "", b = ""] = whenCols.map((i) => r[i]);
      const text = a.includes(":") ? a : `${a} ${b}`;
      return text.includes(":") ? parseTime(text) : null; // a date alone can't place a reading
    };
    const ci = table[head].findIndex((c) => isTemp(c) && !isTime(c));
    const fahrenheit = /°\s*f|fahrenheit|\(f\)|_f$/i.test(table[head][ci]);

    const readings = [];
    let skipped = 0;
    for (const r of table.slice(head + 1)) {
      const t = when(r);
      const raw = (r[ci] || "").replace(",", ".");
      let c = raw === "" ? NaN : Number(raw);
      if (fahrenheit) c = (c - 32) / 1.8;
      if (t === null || !(c >= LIMITS.plausible[0] && c <= LIMITS.plausible[1])) skipped++;
      else readings.push({ t, c });
    }
    if (readings.length < 2) {
      throw new Error("Fewer than two usable readings. Times must look like 2026-01-31 14:20.");
    }
    readings.sort((a, b) => a.t - b.t);
    return { readings, skipped, fahrenheit };
  }

  // Columns: vaccine, doses, vvm, freeze, arrived, used_before, expires. Order does not matter.
  function parseStock(text) {
    const [head, ...body] = rows(text);
    const names = (head || []).map((h) => h.toLowerCase());
    for (const need of ["vaccine", "vvm", "freeze"]) {
      if (!names.includes(need)) throw new Error(`The stock list needs a "${need}" column.`);
    }
    return body.map((r, i) => {
      const get = (n) => r[names.indexOf(n)] || "";
      return toBatch({
        vaccine: get("vaccine"), doses: get("doses"), vvm: get("vvm"), freeze: get("freeze"),
        arrived: get("arrived"), used_before: get("used_before"), expires: get("expires"),
      }, i + 1);
    });
  }

  // Text fields -> a checked batch. A wrong value is an error; a missing one is reported later.
  function toBatch(f, n) {
    const bad = (what) => { throw new Error(`Stock row ${n} (${f.vaccine || "no name"}): ${what}`); };
    const date = (name) => {
      if (!f[name]) return null;
      return parseTime(f[name]) ?? bad(`${name} must look like 2026-01-31.`);
    };
    const number = (name, max) => {
      const v = Number(f[name] || 0);
      return v >= 0 && v <= max ? v : bad(`${name} must be a number from 0 to ${max}.`);
    };
    const digits = f.vvm.toUpperCase().replace(/^VVM\s*/, "");
    if (digits && !VVM["VVM" + digits]) bad(`unknown VVM type "${f.vvm}".`);
    const freeze = f.freeze.toLowerCase();
    if (freeze && !["ok", "shake", "hold"].includes(freeze)) bad('freeze must be "ok", "shake" or "hold".');
    return {
      vaccine: f.vaccine || `Batch ${n}`, doses: number("doses", 1e7), vvm: digits && "VVM" + digits, freeze,
      arrived: date("arrived"), usedBefore: number("used_before", 100) / 100, expires: date("expires"),
    };
  }

  function hours(ms) {
    if (ms < HOUR) return `${Math.max(1, Math.round(ms / MIN))} min`;
    return ms < 2 * DAY ? `${Math.round(ms / HOUR)} h` : `${(ms / DAY).toFixed(1)} days`;
  }

  const api = { VVM, LIMITS, STATUS, DAY, HOUR, MIN, daysToDiscard, heatUsed, assess, assessAll,
    fridgeSummary, parseTime, parseLog, parseStock, toBatch, hours };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.Coldtrace = api;
})(this);
