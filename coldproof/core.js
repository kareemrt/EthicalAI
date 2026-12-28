// Pure logic: CSV text in, findings out. No DOM, no network, no clock.
// Timestamps are local wall-clock time stored as UTC milliseconds, so the
// reader's own time zone can never shift a reading into the wrong hour.

const MINUTE = 60e3, HOUR = 60 * MINUTE, DAY = 24 * HOUR;
const MIN_EPISODE = 60;         // minutes; shorter dips could be an open window
const INSPECT_DAYS = 14;        // recent days used to suggest inspection hours
const PLAUSIBLE_INDOOR = [20, 120]; // °F; outside this the sensor is faulty

const dateOf = t => new Date(t).toISOString().slice(0, 10);
const hourOf = t => Math.floor((t % DAY) / HOUR);

// ---------- Reading logs ----------

function splitRow(line, sep) {
  const cells = [];
  let cell = "", quoted = false;
  for (const ch of line) {
    if (ch === '"') quoted = !quoted;
    else if (ch === sep && !quoted) { cells.push(cell.trim()); cell = ""; }
    else cell += ch;
  }
  return [...cells, cell.trim()];
}

function parseTime(text, dayFirst) {
  const m = text.match(/^(\d{1,4})[-/.](\d{1,2})[-/.](\d{1,4})[T ,]+(\d{1,2}):(\d{2})(?::\d{2}(?:\.\d+)?)?\s*([ap]m)?/i);
  if (!m) return NaN;
  let [year, month, day] = m[1].length === 4 ? [m[1], m[2], m[3]]
    : dayFirst ? [m[3], m[2], m[1]] : [m[3], m[1], m[2]];
  if (year < 100) year = 2000 + +year;
  let hour = +m[4];
  if (m[6]) hour = hour % 12 + (/p/i.test(m[6]) ? 12 : 0);
  const t = Date.UTC(year, month - 1, day, hour, +m[5]);
  // Reject dates that JavaScript would silently roll over, such as 13/45.
  const d = new Date(t);
  return d.getUTCMonth() === month - 1 && d.getUTCDate() === +day && hour < 24 ? t : NaN;
}

// Returns { readings: [{ t, f }], skipped, notes }. Throws a readable error if unusable.
function parseLog(csv, { indoor = true } = {}) {
  const lines = csv.replace(/^\uFEFF/, "").split(/\r?\n/).filter(l => l.trim());
  const isTime = c => /^(date|time)|time.?stamp|date.?time/i.test(c);
  const isTemp = c => /temp|fahrenheit|celsius|°\s?[fc]/i.test(c) && !/dew|humid|feels|wet/i.test(c);

  let sep, head, at = -1;
  for (let i = 0; i < Math.min(lines.length, 30) && at < 0; i++) {
    sep = [",", ";", "\t"].find(s => lines[i].includes(s));
    head = sep ? splitRow(lines[i], sep) : [];
    if (head.some(isTime) && head.some(isTemp)) at = i;
  }
  if (at < 0) throw Error("Could not find a header row with a time column and a temperature column.");

  const temp = head.findIndex(isTemp);
  const when = head.findIndex(isTime);
  // Some loggers put the date and the time in two columns.
  const clock = /^date$/i.test(head[when]) ? head.findIndex(c => /^time$/i.test(c)) : -1;
  const rows = lines.slice(at + 1).map(l => splitRow(l, sep));
  const stamps = rows.map(r => clock < 0 ? r[when] ?? "" : `${r[when]} ${r[clock]}`);
  const notes = [];

  if (stamps.some(s => /\d\s?(Z|UTC|GMT)$/i.test(s)))
    throw Error("These times are in UTC. Export the log in local time, or the night and day limits will be wrong.");

  // 13/12 can only be day-first and 12/13 only month-first; otherwise assume US order.
  const slashed = stamps.map(s => s.match(/^(\d{1,2})[-/.](\d{1,2})[-/.]/)).filter(Boolean);
  const dayFirst = slashed.some(m => m[1] > 12);
  if (slashed.length && !dayFirst && !slashed.some(m => m[2] > 12))
    notes.push("Dates could be read two ways; they were read as month/day/year.");

  const values = rows.map(r => parseFloat(r[temp]));
  const label = head[temp];
  let celsius = /celsius|°\s?c|_c$|\bc\b/i.test(label);
  if (!celsius && !/fahrenheit|°\s?f|_f$|\bf\b/i.test(label)) {
    if (!indoor) throw Error("Add the unit to the outdoor temperature heading, for example “Temperature (F)”.");
    const sorted = values.filter(Number.isFinite).sort((a, b) => a - b);
    celsius = sorted[sorted.length >> 1] < 35;
    notes.push(`The file does not name a unit; temperatures were read as °${celsius ? "C" : "F"}.`);
  }

  const readings = [];
  rows.forEach((_, i) => {
    const t = parseTime(stamps[i], dayFirst);
    const f = celsius ? values[i] * 9 / 5 + 32 : values[i];
    const real = !indoor || (f >= PLAUSIBLE_INDOOR[0] && f <= PLAUSIBLE_INDOOR[1]);
    if (Number.isFinite(t) && Number.isFinite(f) && real) readings.push({ t, f });
  });
  if (readings.length < 2) throw Error("No usable readings found. Check the date and temperature columns.");
  readings.sort((a, b) => a.t - b.t);
  return { readings, skipped: rows.length - readings.length, notes };
}

// ---------- Applying the rule ----------

function limitAt(rule, t) {
  const d = new Date(t);
  const md = (d.getUTCMonth() + 1) * 100 + d.getUTCDate();
  const [start, end] = rule.season;
  if (md < start && md > end) return null; // every season here spans New Year
  const minute = (t % DAY) / MINUTE;
  return minute >= rule.day.from && minute < rule.day.to ? rule.day : rule.night;
}

// Labels each reading: cold | ok | unknown (needs outdoor data) | off (no limit applies).
function judge(readings, rule, outdoor, margin) {
  let j = 0;
  return readings.map(({ t, f }) => {
    const period = limitAt(rule, t);
    if (!period) return { t, f, state: "off" };
    const below = period.limit - f;
    if (below <= margin) return { t, f, below, state: "ok" };
    if (period.outdoorBelow === undefined) return { t, f, below, state: "cold" };

    while (j + 1 < outdoor.length && Math.abs(outdoor[j + 1].t - t) <= Math.abs(outdoor[j].t - t)) j++;
    const near = outdoor[j] && Math.abs(outdoor[j].t - t) <= HOUR;
    if (!near) return { t, f, below, state: "unknown" };
    return { t, f, below, state: outdoor[j].f < period.outdoorBelow ? "cold" : "off" };
  });
}

// The time between two readings is cold only if both ends are, and never across a gap.
function toSpans(points) {
  const steps = points.slice(1).map((p, i) => (p.t - points[i].t) / MINUTE).sort((a, b) => a - b);
  const maxGap = Math.min(90, Math.max(10, 2.5 * steps[steps.length >> 1]));
  const spans = [];
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1], b = points[i], minutes = (b.t - a.t) / MINUTE;
    if (!minutes || minutes > maxGap) continue;
    const both = [a.state, b.state];
    const state = both.includes("off") ? "off" : both.includes("ok") ? "ok"
      : both.includes("unknown") ? "unknown" : "cold";
    spans.push({ from: a.t, to: b.t, minutes, state, below: Math.min(a.below, b.below), low: Math.min(a.f, b.f) });
  }
  return spans;
}

function toEpisodes(spans) {
  const runs = [];
  let run = null;
  for (const s of spans) {
    if (s.state !== "cold") { run = null; continue; }
    if (run && run.to === s.from) {
      run.to = s.to; run.minutes += s.minutes; run.low = Math.min(run.low, s.low); run.spans.push(s);
    } else runs.push(run = { from: s.from, to: s.to, minutes: s.minutes, low: s.low, spans: [s] });
  }
  return runs.filter(r => r.minutes >= MIN_EPISODE);
}

// One cell per date and hour, holding whichever state filled at least half the hour.
function toGrid(spans, counted) {
  const grid = new Map();
  for (const s of spans) {
    const date = dateOf(s.from), h = hourOf(s.from);
    if (!grid.has(date)) grid.set(date, Array.from({ length: 24 }, () => ({ cold: 0, unknown: 0, seen: 0, sum: 0 })));
    const c = grid.get(date)[h];
    c.seen += s.minutes;
    if (counted.has(s)) { c.cold += s.minutes; c.sum += s.below * s.minutes; }
    if (s.state === "unknown") c.unknown += s.minutes;
  }
  return [...grid].map(([date, cells]) => ({
    date,
    hours: cells.map(c => c.seen < 30 ? { state: "none" }
      : c.cold >= 30 ? { state: "cold", below: c.sum / c.cold }
      : c.unknown >= 30 ? { state: "unknown" } : { state: "ok" }),
  }));
}

// Three-hour window in [first, last) that was most reliably cold on recent days.
function bestWindow(byHour, first, last) {
  let best = null;
  for (let h = first; h + 3 <= last; h++) {
    const w = byHour.slice(h, h + 3);
    const seen = Math.min(...w.map(x => x.seen));
    const rate = w.reduce((n, x) => n + x.cold, 0) / w.reduce((n, x) => n + x.seen, 0);
    if (seen >= 3 && rate > (best?.rate ?? 0)) best = { from: h, to: h + 3, rate };
  }
  return best;
}

function analyse(readings, rule, { outdoor = [], margin = 1 } = {}) {
  const spans = toSpans(judge(readings, rule, outdoor, margin));
  const episodes = toEpisodes(spans);
  const counted = new Set(episodes.flatMap(e => e.spans));
  const grid = toGrid(spans, counted);

  const coldByDate = new Map();
  for (const s of counted) coldByDate.set(dateOf(s.from), (coldByDate.get(dateOf(s.from)) ?? 0) + s.minutes);

  const lastDay = Date.parse(dateOf(readings.at(-1).t));
  const recent = grid.filter(r => lastDay - Date.parse(r.date) < INSPECT_DAYS * DAY);
  const byHour = Array.from({ length: 24 }, (_, h) => {
    const seen = recent.filter(r => !["none", "unknown"].includes(r.hours[h].state));
    return { seen: seen.length, cold: seen.filter(r => r.hours[h].state === "cold").length };
  });
  // Only call daytime legal if it was measured and proven, never because data is missing.
  const daytime = byHour.slice(8, 20), unknownHour = recent.some(r => r.hours.slice(8, 20).some(c => c.state === "unknown"));
  const daytimeLegal = !unknownHour && daytime.every(h => h.seen >= 3 && h.cold / h.seen < 1 / 3);
  const hours = state => spans.filter(s => s.state === state).reduce((n, s) => n + s.minutes, 0) / 60;

  return {
    from: readings[0].t, to: readings.at(-1).t, margin, episodes, grid, byHour,
    coldDays: [...coldByDate.values()].filter(m => m >= MIN_EPISODE).length,
    loggedDays: grid.length,
    coldHours: episodes.reduce((n, e) => n + e.minutes, 0) / 60,
    unknownHours: hours("unknown"),
    lowest: episodes.length ? Math.min(...episodes.map(e => e.low)) : null,
    bestAny: bestWindow(byHour, 0, 24),
    bestDaytime: bestWindow(byHour, 8, 20),
    daytimeLegal,
  };
}

// ---------- Words ----------

const clock = h => `${h % 12 || 12} ${h % 24 < 12 ? "am" : "pm"}`;
const showDate = t => new Date(t).toLocaleDateString("en-US", { timeZone: "UTC", month: "short", day: "numeric", year: "numeric" });
const showTime = t => new Date(t).toLocaleTimeString("en-US", { timeZone: "UTC", hour: "numeric", minute: "2-digit" });
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;

function letter(result, rule, { name = "", address = "" } = {}) {
  const worst = [...result.episodes].sort((a, b) => b.minutes - a.minutes).slice(0, 3).sort((a, b) => a.from - b.from);
  return `To the owner or manager,

The heat at ${address || "[your address and apartment]"} has been below the legal minimum.

The rule in ${rule.name}: ${rule.text}

My thermometer log from ${showDate(result.from)} to ${showDate(result.to)} shows ${plural(result.episodes.length, "period")} of an hour or more below that minimum, about ${plural(Math.round(result.coldHours), "hour")} in total. The lowest reading was ${result.lowest.toFixed(1)}°F. The longest ${worst.length === 1 ? "was" : "were"}:

${worst.map(e => `- ${showDate(e.from)}, ${showTime(e.from)}: ${(e.minutes / 60).toFixed(1)} hours, down to ${e.low.toFixed(1)}°F`).join("\n")}

These figures leave out any reading within ${result.margin}°F of the limit, to allow for thermometer error.

Please restore the required heat now and tell me in writing what was wrong and when it was fixed. The full log is available on request.

${name || "[your name]"}
[date]`;
}

if (typeof module !== "undefined")
  module.exports = { parseLog, analyse, letter, clock, showDate, showTime, plural, dateOf };
