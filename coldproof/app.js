// The page: reads the form, runs core.js, draws the result.

const $ = id => document.getElementById(id);
let logs = { indoor: null, outdoor: null }; // each { readings, skipped, notes }
let isDemo = false, result = null;

const coldClass = below => below < 3 ? "cold1" : below < 6 ? "cold2" : "cold3";
const LEGEND = [
  ["ok", "Legal, or no limit applied"], ["cold1", "Under 3°F below"], ["cold2", "3 to 6°F below"],
  ["cold3", "6°F or more below"], ["unknown", "Needs outdoor data"], ["none", "No readings"],
];

function drawChart({ grid, byHour, from, to }) {
  const LEFT = 52, W = 27, H = 16, TOP = 18, width = LEFT + 24 * W + 4;
  const rows = grid.length, base = TOP + rows * H + 74;
  const out = [];
  const x = h => LEFT + h * W;
  for (let h = 0; h < 24; h += 3) out.push(`<text x="${x(h)}" y="12">${clock(h)}</text>`);

  grid.forEach(({ date, hours }, r) => {
    const y = TOP + r * H;
    const day = showDate(Date.parse(date)).replace(/, \d+$/, "");
    if (rows < 32 || r % 7 === 0) out.push(`<text x="0" y="${y + 12}">${day}</text>`);
    hours.forEach((c, h) => {
      const words = { ok: "legal, or no limit applied", none: "no readings", unknown: "too cold, but needs outdoor data", cold: `${c.below?.toFixed(1)}°F below the limit` }[c.state];
      const cls = c.state === "cold" ? coldClass(c.below) : c.state;
      out.push(`<rect class="${cls}" x="${x(h) + 1}" y="${y + 1}" width="${W - 2}" height="${H - 2}" rx="2" data-tip="${day}, ${clock(h)}: ${words}"/>`);
    });
  });

  out.push(`<text class="strong" x="${LEFT}" y="${TOP + rows * H + 22}">How often each hour was too cold, last ${INSPECT_DAYS} days</text>`);
  byHour.forEach(({ cold, seen }, h) => {
    const height = seen ? cold / seen * 36 : 0;
    if (height) out.push(`<path class="bar" d="M${x(h) + 3},${base} v${-(height - 3)} q0,-3 3,-3 h${W - 12} q3,0 3,3 v${height - 3} z"/>`);
    if (cold / seen >= 0.3) out.push(`<text x="${x(h) + W / 2}" y="${base - height - 3}" text-anchor="middle">${Math.round(cold / seen * 100)}%</text>`);
    out.push(`<rect x="${x(h)}" y="${base - 40}" width="${W}" height="40" fill="transparent" data-tip="${clock(h)}: too cold on ${cold} of ${plural(seen, "day")}"/>`);
  });
  out.push(`<line class="axis" x1="${LEFT}" x2="${x(24)}" y1="${base}" y2="${base}"/>`);

  $("chart").innerHTML = `<svg viewBox="0 0 ${width} ${base + 6}" role="img" aria-label="Hour-by-hour chart from ${showDate(from)} to ${showDate(to)}. The table below lists every cold period.">${out.join("")}</svg>`;
}

function inspectText({ bestAny: any, bestDaytime: day, daytimeLegal }) {
  const say = w => `${clock(w.from)} to ${clock(w.to)} (too cold ${Math.round(w.rate * 100)}% of the time)`;
  if (!any) return "The last two weeks of the log do not show a repeating cold time to aim for. Report the problem while it is happening.";
  let text = `Over the last two weeks your home was most often too cold from ${say(any)}. Tell the inspector this when you file, and call again while it is happening.`;
  if (daytimeLegal) text += " Between 8 am and 8 pm it was usually legal, so a daytime visit would probably miss the problem.";
  else if (day?.rate >= 1 / 3 && day.from !== any.from) text += ` If they only come between 8 am and 8 pm, the best chance is ${say(day)}.`;
  return text;
}

function render() {
  const rule = RULES[$("place").value];
  $("outdoorField").hidden = !rule.day.outdoorBelow;
  $("measure").textContent = rule.measure;
  $("rule").innerHTML = `<b>Rule used, ${rule.name}.</b> ${rule.text} <a href="${rule.source}">Source</a>, checked December 2026.`;
  $("result").hidden = !logs.indoor;
  if (!logs.indoor) return;

  result = analyse(logs.indoor.readings, rule, { outdoor: logs.outdoor?.readings, margin: +$("margin").value });
  const { episodes, coldDays, loggedDays, coldHours, unknownHours, lowest } = result;
  const found = episodes.length > 0;

  $("demoNote").hidden = !isDemo;
  $("verdict").textContent = found
    ? `Below the legal limit on ${coldDays || 1} of ${plural(loggedDays, "day")}`
    : unknownHours ? "Not proven yet: outdoor temperatures are missing" : "No period of an hour or more below the legal limit";
  $("context").textContent = `${showDate(result.from)} to ${showDate(result.to)}. ` + (found
    ? `${plural(episodes.length, "cold period")} totalling ${plural(Math.round(coldHours), "hour")}, down to ${lowest.toFixed(1)}°F. Readings within ${result.margin}°F of the limit are not counted.`
    : `Readings within ${result.margin}°F of the limit are not counted.`);

  const notes = [...logs.indoor.notes, ...(logs.outdoor?.notes ?? [])];
  if (logs.indoor.skipped) notes.push(`${plural(logs.indoor.skipped, "row")} could not be read or looked like a sensor fault, and ${logs.indoor.skipped === 1 ? "was" : "were"} left out.`);
  $("notes").replaceChildren(...notes.map(n => Object.assign(document.createElement("li"), { textContent: n })));
  if (unknownHours) {
    const [lat, lon] = rule.weatherAt;
    const url = `https://archive-api.open-meteo.com/v1/archive?latitude=${lat}&longitude=${lon}&start_date=${dateOf(result.from)}&end_date=${dateOf(result.to)}&hourly=temperature_2m&temperature_unit=fahrenheit&timezone=auto&format=csv`;
    $("notes").insertAdjacentHTML("beforeend", `<li>${plural(Math.round(unknownHours), "daytime hour")} under ${rule.day.limit}°F cannot be counted until you add outdoor temperatures. <a href="${url}">Download them for these dates</a> from Open-Meteo (this shares only the dates and the city), then add the file above.</li>`);
  }

  $("inspect").textContent = found ? inspectText(result) : "Nothing to inspect for in this log. Keep logging: one cold night can change the answer.";
  drawChart(result);
  $("episodes").innerHTML = episodes.map(e =>
    `<tr><td>${showDate(e.from)}, ${showTime(e.from)}</td><td>${showDate(e.to)}, ${showTime(e.to)}</td><td>${(e.minutes / 60).toFixed(1)}</td><td>${e.low.toFixed(1)}°F</td></tr>`,
  ).join("") || `<tr><td colspan="4">None</td></tr>`;
  $("letterBox").hidden = $("copy").hidden = !found;
  renderLetter();
}

function renderLetter() {
  if (result?.episodes.length)
    $("letter").textContent = letter(result, RULES[$("place").value], { name: $("name").value, address: $("address").value });
}

async function load(kind, file) {
  if (isDemo) { logs = { indoor: null, outdoor: null }; isDemo = false; }
  logs[kind] = null;
  $("message").textContent = "";
  try {
    if (file) logs[kind] = parseLog(await file.text(), { indoor: kind === "indoor" });
  } catch (e) {
    $("message").textContent = `${file.name}: ${e.message}`;
  }
  render();
}

$("place").innerHTML = Object.entries(RULES).map(([id, r]) => `<option value="${id}">${r.name}</option>`).join("");
$("legend").innerHTML = LEGEND.map(([cls, words]) => `<span><svg viewBox="0 0 14 14"><rect class="${cls}" x="1" y="1" width="12" height="12" rx="2"/></svg>${words}</span>`).join("");
for (const id of ["place", "margin"]) $(id).addEventListener("change", render);
for (const id of ["name", "address"]) $(id).addEventListener("input", renderLetter);
for (const kind of ["indoor", "outdoor"]) $(kind).addEventListener("change", e => load(kind, e.target.files[0]));

$("demo").addEventListener("click", () => {
  const csv = sampleLogs();
  $("form").reset();
  $("message").textContent = "";
  logs = { indoor: parseLog(csv.indoor), outdoor: parseLog(csv.outdoor, { indoor: false }) };
  isDemo = true;
  render();
});
$("copy").addEventListener("click", async () => {
  await navigator.clipboard.writeText($("letter").textContent);
  $("copy").textContent = "Copied";
  setTimeout(() => $("copy").textContent = "Copy letter", 2000);
});
$("print").addEventListener("click", () => print());

const hideTip = () => { $("tip").hidden = true; };
$("chart").addEventListener("pointermove", e => {
  const words = e.target.dataset.tip;
  if (!words) return hideTip();
  $("tip").textContent = words;
  $("tip").hidden = false;
  $("tip").style.left = `${Math.min(e.clientX + 12, innerWidth - 250)}px`;
  $("tip").style.top = `${e.clientY + 16}px`;
});
$("chart").addEventListener("pointerleave", hideTip);

render();
