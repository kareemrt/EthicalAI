// Connects the page to the rules and the queue. Contact details only ever become text nodes, never HTML.

const { HOUR, DAY, TIER } = Rules;
const $ = (id) => document.getElementById(id);

let list = null;        // { text } of the open contact list
let called = new Set(); // rows ticked off, by row number
let followClock = true; // false once someone sets the time by hand
let showingDemo = false;
let latest = null;      // the plan on screen, for saving

// Small helpers

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children.filter((c) => c != null));
  return node;
}

const format = (t, options) => new Date(t).toLocaleString("en-GB", { timeZone: "UTC", ...options });
const dayName = (t) => format(t, { weekday: "short", day: "numeric", month: "short" }).replace(",", "");
const clock = (t) => format(t, { hour: "2-digit", minute: "2-digit" });
const when = (t) => `${dayName(t)} ${clock(t)}`;
const iso = (t) => new Date(t).toISOString().slice(0, 16).replace("T", " ");
const people = (n) => `${n} ${n === 1 ? "person" : "people"}`;
const wallClock = () => { const d = new Date(); return Math.floor((d - d.getTimezoneOffset() * 60e3) / 60e3) * 60e3; };

// Reading the settings. Returns null, with the browser pointing at the field, if something is off.

function readSettings() {
  const minutes = (id) => { const [h, m] = $(id).value.split(":").map(Number); return h * 60 + m; };
  const closed = $("closed").value.split(/[\s,;]+/).filter(Boolean).map(Roster.parseTime);
  $("closed").setCustomValidity(closed.some(Number.isNaN) ? "Write dates like 2027-01-18, separated by spaces." : "");
  const long = minutes("close") - minutes("open") >= Number($("minutes").value);
  $("close").setCustomValidity(long ? "" : "Opening hours are too short for one call.");
  const closedDays = new Set([...$("weekdays").querySelectorAll("input:not(:checked)")].map((box) => Number(box.value)));
  $("weekdays").querySelector("input").setCustomValidity(closedDays.size === 7 ? "Open on at least one day." : "");
  if (!$("settings").reportValidity()) return null;

  return {
    now: Roster.parseTime($("now").value),
    callers: Number($("callers").value),
    callMinutes: Number($("minutes").value),
    leadHours: Number($("lead").value),
    rash: $("rash").value ? Roster.parseTime($("rash").value) : null,
    hours: { open: minutes("open") * 60e3, close: minutes("close") * 60e3, closedDays, closedDates: new Set(closed) },
  };
}

// Making the plan

function makePlan(opts) {
  const { people: everyone, problems, unread } = Roster.read(list.text, opts.now);
  for (const p of everyone) p.plan = Rules.assess(p);
  if (opts.rash !== null) {
    for (const p of everyone.filter((p) => Roster.outsideInfectiousPeriod(p, opts.rash))) {
      problems.push(`${p.name} was exposed outside the infectious period (4 days before to 4 days after the rash). Check the dates.`);
    }
  }

  const isCalled = (p) => p.called || called.has(p.row);
  const waiting = everyone.filter((p) => p.plan.tier !== null && !isCalled(p));
  const calls = waiting.map((p) => ({ household: p.household, tier: p.plan.tier, deadline: p.plan.deadline }));
  Queue.schedule(calls, opts).forEach((result, i) => Object.assign(waiting[i], result));
  waiting.sort((a, b) => a.call - b.call || a.household.localeCompare(b.household) || a.plan.tier - b.plan.tier);

  return {
    opts, problems, unread, everyone, waiting, calls,
    done: everyone.filter((p) => p.plan.tier !== null && isCalled(p)),
    safe: everyone.filter((p) => p.plan.tier === null),
  };
}

// Drawing

function update() {
  if (!list) return;
  const opts = readSettings();
  latest = opts && makePlan(opts);
  $("stale").textContent = latest ? "" : "The plan below is out of date. Fix the setting marked above.";
  $("save").disabled = $("print").disabled = !latest;
  if (!latest) return;
  drawSummary(latest);
  drawProblems(latest);
  drawCalls(latest);
  drawRest(latest);
}

function drawSummary({ opts, calls, waiting, everyone, done }) {
  const count = (outcome) => Queue.count(waiting, outcome);
  const inTime = count("in time"), missed = count("missed"), unreachable = count("unreachable"), expired = count("expired");
  const losing = missed + unreachable;
  const box = $("summary");
  box.className = losing ? "bad" : "good";

  const headline =
    !everyone.length ? "No contacts could be read" :
    !waiting.length ? (done.length ? "Every call is made" : "Nobody on this list needs urgent treatment") :
    losing ? `${people(losing)} will miss the treatment window` :
    inTime ? `All ${people(inTime)} still in time can be reached` : "The window has shut for everyone left";
  const lost = waiting.filter((p) => p.outcome === "missed" || p.outcome === "unreachable");
  const lostIn = (tier) => lost.filter((p) => p.plan.tier === tier).length;
  const whoLoses = [
    [lostIn(TIER.HIGH_RISK), "at high risk"], [lostIn(TIER.UNPROTECTED), "with no proof of immunity"], [lostIn(TIER.ONE_DOSE), "partly protected by one dose"],
  ].filter(([n]) => n).map(([n, who]) => `${n} ${who}`).join(", ");
  const facts = [
    losing && `Of these: ${whoLoses}.`,
    inTime && losing && `${people(inTime)} can be reached in time.`,
    unreachable && `For ${unreachable}, the clinic is closed until after the window shuts.`,
    missed && `For ${missed}, there are not enough callers.`,
    expired && `For ${expired}, the window had already shut.`,
  ].filter(Boolean).join(" ");

  const fixes = [];
  if (missed) {
    const needed = Queue.callersNeeded(calls, opts);
    fixes.push(`Have ${needed} people calling instead of ${opts.callers}: ${missed} more in time`);
  }
  const day = losing ? Queue.bestDayToOpen(calls, opts) : null;
  if (day) fixes.push(`Open on ${dayName(day.day)}: ${day.gained} more in time`);

  const inListOrder = Queue.count(Queue.listOrder(calls, opts), "in time");
  box.replaceChildren(...[
    el("h2", { textContent: headline }),
    facts && el("p", { textContent: facts }),
    fixes.length && el("div", { className: "fixes" }, el("h3", { textContent: fixes.length > 1 ? "What would help (either one)" : "What would help" }),
      el("ul", {}, ...fixes.map((f) => el("li", { textContent: f })))),
    inTime > inListOrder && el("p", { className: "quiet", textContent: `Calling in the order of the list would reach ${inListOrder} in time. This order reaches ${inTime}.` }),
  ].filter(Boolean));
}

function drawProblems({ problems }) {
  $("problems").hidden = !problems.length;
  $("problems").replaceChildren(
    el("h3", { textContent: "Check these" }),
    el("ul", {}, ...problems.map((p) => el("li", { textContent: p }))));
}

const OUTCOMES = {
  "in time": ["✓", "In time"],
  missed: ["✕", "Not enough callers"],
  unreachable: ["✕", "Clinic closed"],
  expired: ["–", "Window shut"],
};

function drawCalls({ waiting, opts }) {
  $("calls").hidden = !waiting.length;
  if (!waiting.length) return;
  const scale = timeScale(waiting, opts);
  const rows = waiting.map((p, i) => {
    const sameCall = i > 0 && waiting[i - 1].household === p.household;
    const [icon, label] = OUTCOMES[p.outcome];
    const tick = el("input", { type: "checkbox", ariaLabel: `Called ${p.name}` });
    tick.onchange = () => {
      waiting.filter((q) => q.household === p.household).forEach((q) => called.add(q.row));
      update();
    };
    return el("tr", { className: `${p.outcome.replace(" ", "-")}${sameCall ? " same" : ""}` },
      el("td", { className: "tick" }, sameCall ? null : tick),
      el("td", { className: "time" }, sameCall ? "same call" : el("b", { textContent: clock(p.call) }), sameCall ? null : el("small", { textContent: dayName(p.call) })),
      el("td", {}, el("b", { textContent: p.name }), el("small", { textContent: p.plan.reason }), sameCall || !p.phone ? null : el("small", { textContent: p.phone })),
      el("td", {}, p.outcome === "expired" ? "Too late to prevent. Ask a clinician, and watch for symptoms" : p.plan.action,
        el("small", { textContent: watchText(p) })),
      el("td", { className: "lane" }, drawLane(p, scale)),
      el("td", { className: "outcome" }, el("b", { textContent: `${icon} ${label}` }), p.outcome === "in time" ? el("small", { textContent: `dose from ${when(p.doseAt)}` }) : null,
        el("small", { textContent: `shuts ${when(p.plan.deadline)}` })));
  });

  $("calls").replaceChildren(
    el("h2", { textContent: "Call in this order" }),
    el("p", { className: "quiet", textContent: "First ask about fever, cough or rash. Someone with symptoms needs to stay home and phone ahead for testing, not come in for a dose." }),
    el("p", { className: "legend" },
      el("span", { className: "key mmr" }), "vaccine (MMR) works", el("span", { className: "key ig" }), "antibodies (IG) work",
      el("span", { className: "key shut" }), "clinic closed", el("span", { className: "key dot" }), "planned call"),
    el("table", {},
      el("thead", {}, el("tr", {}, ...["Done", "Call at", "Who", "Treatment", "", "Result"].map((h) =>
        h ? el("th", { textContent: h }) : el("th", { className: "lane" }, drawAxis(scale))))),
      el("tbody", {}, ...rows)));
}

function watchText(p) {
  const watch = `Watch for symptoms until ${dayName(p.plan.watchUntil)}`;
  if (!p.healthworker) return watch;
  return `${watch}. Off work ${dayName(p.exposed + 5 * DAY)} to ${dayName(p.lastExposed + 21 * DAY)}`;
}

// The timeline: one shared scale, drawn as plain boxes placed by percentage.

function timeScale(waiting, opts) {
  const from = Queue.startOfDay(Math.min(...waiting.map((p) => p.exposed)));
  const to = Math.min(Queue.startOfDay(Math.max(opts.now, ...waiting.map((p) => p.plan.deadline))) + DAY, from + 21 * DAY);
  const at = (t) => `${(Math.min(Math.max(t, from), to) - from) / (to - from) * 100}%`;
  const box = (className, start, end) => {
    const node = el("i", { className });
    node.style.left = at(start);
    if (end !== undefined) node.style.width = `calc(${at(end)} - ${at(start)})`;
    return node;
  };
  const days = [];
  for (let day = from; day < to; day += DAY) days.push(day);
  return { from, to, days, box, opts };
}

function drawAxis({ days, box }) {
  const step = Math.ceil(days.length / 10);
  return el("div", { className: "axis" }, ...days.map((day, i) => {
    const mark = box("day", day, day + DAY);
    if (i % step === 0) mark.textContent = format(day, { weekday: "short" });
    return mark;
  }));
}

function drawLane(p, { to, days, box, opts }) {
  const marks = days.filter((day) => !Queue.isOpenDay(day, opts.hours)).map((day) => box("shut", day, day + DAY));
  let start = p.exposed;
  for (const w of p.plan.windows) { marks.push(box(w.kind.toLowerCase(), start, w.until)); start = w.until; }
  marks.push(box("now", opts.now));
  if (p.call < to) marks.push(box("dot", p.call));
  const title = `Exposed ${when(p.exposed)}. ${p.plan.windows.map((w) => `${w.kind} until ${when(w.until)}`).join(". ")}. Call ${when(p.call)}.`;
  return el("div", { className: "track", title, role: "img", ariaLabel: title }, ...marks);
}

function drawRest({ safe, done }) {
  const group = (title, members, text) => members.length ? el("details", {},
    el("summary", { textContent: `${title} (${members.length})` }),
    el("ul", {}, ...members.map((p) => el("li", {}, el("b", { textContent: p.name }), ` ${text(p)}`)))) : null;
  $("rest").hidden = !safe.length && !done.length;
  const undo = el("button", { textContent: "Undo ticks" });
  undo.onclick = () => { called = new Set(); update(); };
  $("rest").replaceChildren(...[
    group("No urgent call needed", safe, (p) => p.plan.reason + (p.plan.action.startsWith("Second") ? `. ${p.plan.action}` : "")),
    group("Called", done, (p) => `${p.plan.action}. ${watchText(p)}`),
    called.size ? undo : null,
  ].filter(Boolean));
}

// Saving

function download(name, text) {
  const link = el("a", { href: URL.createObjectURL(new Blob(["\uFEFF" + text], { type: "text/csv" })), download: name });
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}

function savePlan() {
  const { waiting, done, safe, unread } = latest;
  const rows = [...waiting, ...done, ...safe].map((p) => {
    const flags = done.includes(p) && !p.called ? `${p.cell.flags ?? ""} called`.trim() : p.cell.flags;
    return [
      ...Roster.COLUMNS.map((c) => (c === "flags" ? flags : p.cell[c])),
      waiting.includes(p) ? iso(p.call) : "", p.plan.action, p.plan.deadline ? iso(p.plan.deadline) : "",
      waiting.includes(p) ? p.outcome : "", iso(p.plan.watchUntil).slice(0, 10),
    ];
  });
  download("call-plan.csv", Roster.toCsv([[...Roster.COLUMNS, ...Roster.PLAN_COLUMNS], ...rows, ...unread.map((cell) => Roster.COLUMNS.map((c) => cell[c]))]));
}

// Starting up

function openList(text) {
  list = { text };
  called = new Set();
  update();
}

function setNow(t) { $("now").value = iso(t).replace(" ", "T"); }

["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].forEach((name, i) => {
  $("weekdays").append(el("label", {}, el("input", { type: "checkbox", value: (i + 1) % 7, checked: i < 5 }), name));
});
setNow(wallClock());
setInterval(() => { if (followClock) { setNow(wallClock()); update(); } }, 60e3);

$("file").onchange = async (event) => {
  const [file] = event.target.files;
  if (!file) return;
  if (showingDemo) { // the example's date and holidays must not leak into a real list
    showingDemo = false;
    followClock = true;
    setNow(wallClock());
    $("rash").value = $("closed").value = "";
  }
  openList(await file.text());
  event.target.value = ""; // lets the same file be opened again after an edit
};
$("demo").onclick = () => {
  showingDemo = true;
  followClock = false;
  $("now").value = DEMO.now;
  $("rash").value = DEMO.rash;
  $("closed").value = DEMO.closedDates;
  openList(DEMO.csv);
};
$("template").onclick = () => download("contacts.csv", Roster.COLUMNS.join(",") + "\r\n");
$("save").onclick = savePlan;
$("print").onclick = () => window.print();
$("now").addEventListener("input", () => { followClock = false; });
$("settings").addEventListener("change", update);
$("settings").addEventListener("submit", (event) => event.preventDefault());
