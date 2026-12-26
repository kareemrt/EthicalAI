// The page: reads inputs, calls the engine, draws the answer. All rules live in engine.js.
"use strict";

const C = Coldtrace;
const $ = (id) => document.getElementById(id);
const STORE = "coldtrace-stock";
const FIELDS = ["vaccine", "doses", "vvm", "freeze", "arrived", "used_before", "expires"];
const ICON = { stop: "✕", hold: "!", shake: "⇅", unsure: "?", first: "➜", keep: "✓" };
let log = null;

// Builds elements with textContent, so text from a file can never become HTML.
function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

function say(text, isError = false) {
  $("message").textContent = text;
  $("message").className = isError ? "error" : "";
}

const stamp = (t) => new Date(t).toLocaleString(undefined,
  { timeZone: "UTC", weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

// ---------- stock table ----------

function addRow(values = {}) {
  const pick = (name, options) => {
    const select = el("select", { name }, ...options.map(([value, text]) => el("option", { value, textContent: text })));
    select.value = values[name] || "";
    return select;
  };
  const input = (name, type, extra) => el("input", { name, type, value: values[name] || "", ...extra });
  const controls = [
    input("vaccine", "text"),
    input("doses", "number", { min: 0 }),
    pick("vvm", [["", "Choose"], ...Object.keys(C.VVM).map((v) => [v, v])]),
    pick("freeze", [["", "Choose"], ["ok", "Not harmed"], ["shake", "Shake test"], ["hold", "Set aside"]]),
    input("arrived", "date"),
    input("used_before", "number", { min: 0, max: 100 }),
    input("expires", "date"),
  ];
  const headings = $("stock").querySelectorAll("th");
  controls.forEach((c, i) => c.setAttribute("aria-label", headings[i].textContent));
  const row = el("tr", {}, ...controls.map((c) => el("td", {}, c)));
  row.append(el("td", {}, el("button", {
    textContent: "Remove", onclick() { row.remove(); update(); },
  })));
  $("stock").tBodies[0].append(row);
}

const stockRows = () => [...$("stock").tBodies[0].rows].map((row) =>
  Object.fromEntries(FIELDS.map((f) => [f, row.querySelector(`[name=${f}]`).value.trim()])));

function setStock(rows) {
  $("stock").tBodies[0].replaceChildren();
  rows.forEach(addRow);
}

// Checked batches back to the text the form shows.
function toFields(b) {
  const day = (t) => (t == null ? "" : new Date(t).toISOString().slice(0, 10));
  return { vaccine: b.vaccine, doses: String(b.doses || ""), vvm: b.vvm, freeze: b.freeze, arrived: day(b.arrived),
    used_before: String(+(b.usedBefore * 100).toFixed(1) || ""), expires: day(b.expires) };
}

function saveStock() {
  const clean = (s) => s.replace(/[",;\t]/g, " ").replace(/^[=+@-]+/, ""); // plain cells, never formulas
  const text = [FIELDS, ...stockRows().map((r) => FIELDS.map((f) => clean(r[f])))].map((r) => r.join(",")).join("\n");
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv" }));
  el("a", { href: url, download: "stock.csv" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------- results ----------

function update() {
  const rows = stockRows();
  try { localStorage.setItem(STORE, JSON.stringify(rows)); } catch { /* private mode: just don't save */ }
  $("results").hidden = true;
  if (!log) return;
  let results;
  try {
    results = C.assessAll(rows.map((r, i) => C.toBatch(r, i + 1)), log.readings);
  } catch (e) { return say(e.message, true); }
  describeLog();
  $("results").hidden = false;
  showTiles(results);
  showBatches(results);
  showFridge();
  showOutlook(results);
}

function describeLog() {
  const r = log.readings, mid = r.map((x) => x.c).sort((a, b) => a - b)[r.length >> 1];
  const notes = [`${log.name}: ${r.length} readings, ${stamp(r[0].t)} to ${stamp(r[r.length - 1].t)}.`];
  if (log.fahrenheit) notes.push("Converted from °F.");
  if (log.skipped) notes.push(`${log.skipped} unreadable rows were left out.`);
  if (mid > 30) notes.push("Most readings are above 30. If they are in °F, put °F in the column heading.");
  say(notes.join(" "));
}

function showTiles(results) {
  const tiles = Object.entries(C.STATUS).map(([key, { label }]) => {
    const group = results.filter((r) => r.status === key);
    if (!group.length) return null;
    const doses = group.reduce((n, r) => n + r.batch.doses, 0);
    return el("div", { className: "tile" }, el("span", { className: `status ${key}` }, el("i", { textContent: ICON[key] }), label),
      el("b", { textContent: doses.toLocaleString() }),
      el("small", { textContent: `doses, ${group.length} batch${group.length > 1 ? "es" : ""}` }));
  });
  $("tiles").replaceChildren(...tiles.filter(Boolean));
}

function showBatches(results) {
  $("batches").tBodies[0].replaceChildren(...results.map((r) => {
    const used = el("td", { className: "used" });
    if (r.used == null) used.textContent = "Unknown";
    else {
      const bar = el("span");
      bar.style.width = `${Math.min(100, r.used * 100)}%`;
      const share = r.used < 0.01 ? "<1%" : `${Math.round(r.used * 100)}%`;
      used.append(el("span", { className: "meter" }, bar), el("span", { textContent: share }));
    }
    return el("tr", {},
      el("td", { className: `status ${r.status}` }, el("i", { textContent: ICON[r.status] }), C.STATUS[r.status].label),
      el("td", { textContent: r.batch.vaccine }),
      el("td", { className: "num", textContent: r.batch.doses.toLocaleString() }),
      el("td", { textContent: r.reasons.join(" ") }), used);
  }));
}

function showFridge() {
  const s = C.fridgeSummary(log.readings);
  const parts = [[s.good, "in range"], [s.hot, "above 8 °C"], [s.cold, "between 0 and 2 °C"],
    [s.frozen, "below 0 °C"], [s.missing, "not recorded"]];
  $("fridge").textContent = parts.filter(([ms]) => ms > 0).map(([ms, text]) => `${C.hours(ms)} ${text}`).join(" · ");
  drawChart(s);
}

function showOutlook(results) {
  const c = Number($("ambient").value);
  const left = results.filter((r) => r.used != null && !["stop", "hold"].includes(r.status))
    .map((r) => ({ name: r.batch.vaccine, days: (1 - r.used) * C.daysToDiscard(r.batch.vvm, c) }))
    .sort((a, b) => a.days - b.days)[0];
  $("outlook").textContent = left && c >= 9 && c <= 50 ? `${C.hours(left.days * C.DAY)} (${left.name})` : "no estimate";
}

// ---------- chart ----------

function drawChart(summary) {
  const W = 920, H = 260, L = 40, R = 12, T = 16, B = 28;
  const data = log.readings, t0 = data[0].t, t1 = data[data.length - 1].t;
  const lo = Math.min(-5, Math.floor(summary.min.c / 5) * 5), hi = Math.max(15, Math.ceil((summary.max.c + 1) / 5) * 5);
  const x = (t) => L + ((t - t0) / (t1 - t0 || 1)) * (W - L - R);
  const y = (c) => T + ((hi - c) / (hi - lo)) * (H - T - B);
  const svg = (tag, attrs, text) => {
    const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (text) n.textContent = text;
    return n;
  };
  const root = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img",
    "aria-label": `Fridge temperature, from ${summary.min.c.toFixed(1)} to ${summary.max.c.toFixed(1)} °C` });

  root.append(svg("rect", { x: L, y: y(8), width: W - L - R, height: y(2) - y(8), fill: "var(--safe)" }));
  const stepC = hi - lo > 50 ? 20 : 10;
  for (let c = Math.ceil(lo / stepC) * stepC; c <= hi; c += stepC) {
    root.append(svg("line", { x1: L, x2: W - R, y1: y(c), y2: y(c), stroke: "var(--line)" }),
      svg("text", { x: L - 6, y: y(c) + 4, "text-anchor": "end" }, c === 0 ? "0 °C" : String(c)));
  }
  const days = (t1 - t0) / C.DAY, every = Math.max(1, Math.ceil(days / 7)) * C.DAY;
  for (let t = Math.ceil(t0 / C.DAY) * C.DAY; t <= t1; t += every) {
    if (x(t) > W - 40) break;
    root.append(svg("text", { x: x(t), y: H - 8, "text-anchor": x(t) < L + 20 ? "start" : "middle" },
      new Date(t).toLocaleDateString(undefined, { timeZone: "UTC", day: "numeric", month: "short" })));
  }

  // Break the line where the log is silent, so a gap looks like a gap.
  const path = data.map((r, i) => {
    const jump = i === 0 || r.t - data[i - 1].t > C.LIMITS.maxGap;
    return `${jump ? "M" : "L"}${x(r.t).toFixed(1)} ${y(r.c).toFixed(1)}`;
  }).join("");
  root.append(svg("path", { d: path, fill: "none", stroke: "var(--series)", "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  root.append(svg("text", { x: W - R - 6, y: y(8) + 13, "text-anchor": "end" }, "Safe range, 2 to 8 °C"));

  const label = (r, dy) => {
    const side = x(r.t) > W - 90 ? "end" : x(r.t) < L + 50 ? "start" : "middle";
    root.append(svg("circle", { cx: x(r.t), cy: y(r.c), r: 4, fill: "var(--series)", stroke: "var(--page)", "stroke-width": 2 }),
      svg("text", { x: x(r.t), y: y(r.c) + dy, "text-anchor": side, class: "strong" }, `${r.c.toFixed(1)} °C`));
  };
  if (summary.max.c > C.LIMITS.hotAbove) label(summary.max, -9);
  if (summary.min.c < C.LIMITS.coldBelow) label(summary.min, 18);

  const cross = svg("line", { y1: T, y2: H - B, stroke: "var(--soft)", visibility: "hidden" });
  const tip = el("div", { id: "tip", hidden: true });
  root.append(cross);
  root.onpointermove = (e) => {
    const box = root.getBoundingClientRect();
    const t = t0 + (((e.clientX - box.left) / box.width * W - L) / (W - L - R)) * (t1 - t0);
    let a = 0, b = data.length - 1;
    while (b - a > 1) { const m = (a + b) >> 1; if (data[m].t <= t) a = m; else b = m; }
    const r = Math.abs(data[a].t - t) < Math.abs(data[b].t - t) ? data[a] : data[b];
    const px = x(r.t);
    cross.setAttribute("x1", px); cross.setAttribute("x2", px); cross.setAttribute("visibility", "visible");
    tip.hidden = false;
    tip.textContent = `${r.c.toFixed(1)} °C, ${stamp(r.t)}`;
    tip.style.left = `${Math.min(px / W * box.width + 8, box.width - tip.offsetWidth)}px`;
  };
  root.onpointerleave = () => { tip.hidden = true; cross.setAttribute("visibility", "hidden"); };
  $("chart").replaceChildren(root, tip);
}

// ---------- wiring ----------

function onFile(id, use) {
  $(id).onchange = async (e) => {
    const file = e.target.files[0];
    e.target.value = ""; // so the same file can be opened again
    if (!file) return;
    try { use(await file.text(), file.name); } catch (err) {
      $("results").hidden = true; // never leave old advice on screen under an error
      say(`${file.name}: ${err.message}`, true);
    }
  };
}

onFile("log-file", (text, name) => { log = null; log = { ...C.parseLog(text), name }; update(); });
onFile("stock-file", (text) => { setStock(C.parseStock(text).map(toFields)); update(); });
$("stock").onchange = update;
$("ambient").oninput = update;
$("add").onclick = () => { addRow(); update(); };
$("save").onclick = saveStock;
$("print").onclick = () => print();
$("demo").onclick = () => {
  const hasOwn = stockRows().some((r) => r.vaccine) && log?.name !== "Example (invented data)";
  if (hasOwn && !confirm("Replace your stock list with the example?")) return;
  log = { ...C.parseLog(ColdtraceDemo.log()), name: "Example (invented data)" };
  setStock(C.parseStock(ColdtraceDemo.stock).map(toFields));
  update();
};

try { setStock(JSON.parse(localStorage.getItem(STORE)) || []); } catch { setStock([]); }
if (!$("stock").tBodies[0].rows.length) addRow();
