// Page wiring: form -> state -> Holdover.plan() -> answer. All text is set through
// the DOM (never innerHTML), and state is kept only in this browser.
(function () {
  "use strict";
  const { ASSUMPTIONS, CYLINDERS, cylinderHours, problems, plan } = window.Holdover;
  const { DEVICES, EXAMPLE } = window.HoldoverPresets;
  const KEY = "holdover";
  const HOUR = 3600e3;
  const $ = (id) => document.getElementById(id);

  // ---------- helpers ----------

  function h(tag, props = {}, ...children) {
    const { style, ...rest } = props;
    const node = Object.assign(document.createElement(tag), rest);
    if (style) Object.assign(node.style, style);
    node.append(...children.filter((c) => c != null));
    return node;
  }

  const localStamp = (date) =>
    new Date(date - date.getTimezoneOffset() * 60e3).toISOString().slice(0, 16);

  // Durations round down: never promise a minute that isn't there.
  function duration(hours) {
    if (hours >= ASSUMPTIONS.horizonHours) return "7 days or more";
    const minutes = Math.floor(hours * 60 + 1e-6);
    const [hh, mm] = [Math.floor(minutes / 60), minutes % 60];
    return [hh && `${hh} h`, (mm || !hh) && `${mm} min`].filter(Boolean).join(" ");
  }

  const clock = (date) =>
    date.toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });

  // ---------- state ----------

  const freshExample = () =>
    ({ ...structuredClone(EXAMPLE), isExample: true, start: localStamp(new Date()) });

  function load() {
    try {
      const saved = JSON.parse(localStorage.getItem(KEY));
      if (Array.isArray(saved?.devices) && Array.isArray(saved?.batteries)) return saved;
    } catch { /* storage blocked or damaged: fall through to the example */ }
    return freshExample();
  }

  function save() {
    try { localStorage.setItem(KEY, JSON.stringify(state)); } catch { /* private mode */ }
  }

  let state = load();

  function changed() {
    state.isExample = false;
    save();
    renderAnswer();
  }

  // ---------- inputs ----------

  /** One labelled field bound to item[key]. Blank numbers are stored as null. */
  function field(item, key, label, attrs = {}) {
    const input = h("input", { type: "number", min: 0, step: "any", value: item[key] ?? "", ...attrs });
    if (input.type === "checkbox") input.checked = !!item[key];
    input.addEventListener("input", () => {
      if (input.type === "checkbox") item[key] = input.checked;
      else if (input.type === "number") item[key] = input.value === "" ? null : Number(input.value);
      else item[key] = input.value;
      changed();
    });
    return h("label", { className: input.type }, label, input);
  }

  function card(list, item, ...fields) {
    const remove = h("button", { type: "button", className: "remove", textContent: "Remove" });
    remove.setAttribute("aria-label", `Remove ${item.name || "item"}`);
    remove.onclick = () => { list.splice(list.indexOf(item), 1); renderInputs(); changed(); };
    return h("div", { className: "card" },
      h("div", { className: "row" }, field(item, "name", "Name", { type: "text" }), remove), ...fields);
  }

  function renderInputs() {
    for (const id of ["start", "outageHours", "travelHours", "contacts"]) $(id).value = state[id] ?? "";
    $("devices").replaceChildren(...state.devices.map((d) => card(state.devices, d,
      field(d, "critical", "Can’t go without this", { type: "checkbox" }),
      h("div", { className: "row" },
        field(d, "watts", "Watts"),
        field(d, "startWatts", "Starting watts"),
        field(d, "backupHours", "Own backup (h)")),
      h("div", { className: "row" },
        field(d, "from", "Needed from (0–24)", { max: 24, placeholder: "always" }),
        field(d, "to", "until (0–24)", { max: 24, placeholder: "always" })))));
    $("batteries").replaceChildren(...state.batteries.map((b) => card(state.batteries, b,
      h("div", { className: "row" },
        field(b, "ratedWh", "Capacity (Wh)"),
        field(b, "maxWatts", "Max output (W)"),
        field(b, "chargePct", "Charge at start (%)", { max: 100 })))));
  }

  // ---------- answer ----------

  function verdict(p, start) {
    const at = (hours) => clock(new Date(+start + hours * HOUR));
    const leaveAt = new Date(+start + p.leaveIn * HOUR);
    // Covered only holds for the planned outage; past that, the clock decides.
    const overran = new Date() >= Math.max(leaveAt, +start + state.outageHours * HOUR);
    if (p.covered && !overran) {
      return h("div", { className: "verdict good" },
        h("p", { className: "tag", textContent: "✓ Covered" }),
        h("p", { className: "hero", textContent: "You can stay put" }),
        h("p", { textContent: `Your backup covers the ${duration(state.outageHours)} you planned for. ${p.capped ? "" : `If it looks like lasting longer, leave by ${at(p.leaveIn)}.`}` }));
    }
    const late = overran || leaveAt <= new Date() || p.leaveIn === 0;
    return h("div", { className: "verdict bad" },
      h("p", { className: "tag", textContent: "⚠ Not covered" }),
      h("p", { className: "hero", textContent: late ? "Leave now" : `Leave by ${clock(leaveAt)}` }),
      h("p", { textContent: late
        ? "There isn’t enough safe backup time left to wait and still travel."
        : `Your backup won’t reach the ${duration(state.outageHours)} you planned for. This time leaves room for the journey and a safety margin.` }),
      p.extraWh && h("p", { textContent: `To stay the whole time you’d need about ${p.extraWh.toLocaleString()} Wh more battery.` }));
  }

  const facts = (p) => h("dl", { className: "facts" },
    ...[["Everything on", p.everythingOn], ["Essentials only", p.criticalOnly],
      ["This plan, with margin", p.capped ? ASSUMPTIONS.horizonHours : p.safeHours]]
      .map(([label, hours]) => h("div", {},
        h("dt", { textContent: label }), h("dd", { textContent: duration(hours) }))));

  const STATES = { battery: "On battery", backup: "On its own backup", off: "No power", idle: "Not needed" };

  /** Merge equal neighbouring steps into { state, from, to } in hours. */
  function segments(states, hours) {
    const out = [];
    states.slice(0, Math.round(hours / ASSUMPTIONS.stepHours)).forEach((state, i) => {
      const from = i * ASSUMPTIONS.stepHours;
      const last = out.at(-1);
      if (last?.state === state) last.to = from + ASSUMPTIONS.stepHours;
      else out.push({ state, from, to: from + ASSUMPTIONS.stepHours });
    });
    return out;
  }

  function timeline(p, start) {
    const span = Math.min(ASSUMPTIONS.horizonHours,
      Math.ceil(Math.max(state.outageHours, p.capped ? 0 : p.lasts) * 1.15));
    const pct = (hours) => `${(hours / span) * 100}%`;
    const at = (hours) => clock(new Date(+start + hours * HOUR));
    const seen = new Set();

    const rows = p.runs.map(({ device, states }) => h("div", { className: "lane" },
      h("span", { className: "lane-name", textContent: device.name }),
      h("div", { className: "track" }, ...segments(states, span).map((s) => {
        seen.add(s.state);
        const text = `${device.name}: ${STATES[s.state].toLowerCase()}, ${at(s.from)} to ${at(s.to)}`;
        const bar = h("i", { className: `bar ${s.state}`, title: text, tabIndex: 0,
          style: { left: pct(s.from), width: `calc(${pct(s.to - s.from)} - 2px)` } });
        bar.setAttribute("role", "img");
        bar.setAttribute("aria-label", text);
        return bar;
      }))));

    const step = [1, 2, 3, 6, 12, 24].find((s) => span / s <= 6) ?? 48;
    const ticks = Array.from({ length: Math.floor(span / step) + 1 }, (_, i) =>
      h("span", { textContent: `${i * step} h`, style: { left: pct(i * step) } }));
    const marker = !p.capped && p.leaveIn > 0 && p.leaveIn < span
      ? h("div", { className: "lane marker" }, h("span", { className: "lane-name", textContent: "Leave by" }),
        h("div", { className: "track" }, h("b", { textContent: "▼", title: at(p.leaveIn), style: { left: pct(p.leaveIn) } })))
      : null;

    return h("figure", { className: "timeline" },
      h("figcaption", { textContent: "Hours since the power went out, following this plan" }),
      marker, ...rows,
      h("div", { className: "lane axis" }, h("span"), h("div", { className: "track" }, ...ticks)),
      h("div", { className: "legend" }, ...Object.keys(STATES).filter((s) => seen.has(s))
        .map((s) => h("span", {}, h("i", { className: `bar ${s}` }), STATES[s]))));
  }

  function shedding(p) {
    if (!p.extras.length) return null;
    return h("div", {}, h("h2", { textContent: "What to unplug" }),
      h("table", {},
        h("thead", {}, h("tr", {}, ...["Device", "Do this", "Costs your essentials"]
          .map((t) => h("th", { textContent: t, scope: "col" })))),
        h("tbody", {}, ...p.extras.map((e) => h("tr", {},
          h("td", { textContent: e.device.name }),
          h("td", {}, h("strong", { textContent: e.keep ? "Keep on" : "Unplug" })),
          h("td", { textContent: duration(e.costHours) }))))));
  }

  function renderAnswer() {
    $("example").hidden = !state.isExample;
    const start = new Date(state.start);
    const issues = problems(state);
    if (isNaN(start)) issues.unshift("Enter when the power goes out.");
    $("print").disabled = issues.length > 0;
    if (issues.length) {
      $("answer").replaceChildren(h("div", { className: "verdict" },
        h("p", { className: "hero", textContent: "Almost there" }),
        h("ul", {}, ...issues.map((text) => h("li", { textContent: text })))));
      return;
    }
    const p = plan({ ...state, startHour: start.getHours() + start.getMinutes() / 60 });
    const tooBig = state.batteries.length ? p.tooBig : [];
    $("answer").replaceChildren(...[
      verdict(p, start), facts(p),
      tooBig.length ? h("p", { className: "note", textContent:
        `⚠ No battery here can start: ${tooBig.map((d) => d.name).join(", ")}. Its starting watts are above every battery’s maximum output.` }) : null,
      timeline(p, start), shedding(p),
      state.contacts?.trim() ? h("div", {}, h("h2", { textContent: "People and places" }),
        h("p", { className: "contacts", textContent: state.contacts })) : null,
    ].filter(Boolean));
  }

  function renderCylinder() {
    const hours = cylinderHours($("cylSize").value, $("cylPsi").valueAsNumber, $("cylFlow").valueAsNumber);
    $("cylOut").textContent = Number.isNaN(hours) ? "Enter the gauge pressure and flow."
      : `About ${duration(hours)} at continuous flow, stopping at 200 psi. Add it as the concentrator’s own backup (${(Math.floor(hours * 10) / 10)} h).`;
  }

  // ---------- events ----------

  $("start").addEventListener("input", (e) => { state.start = e.target.value; changed(); });
  $("contacts").addEventListener("input", (e) => { state.contacts = e.target.value; changed(); });
  for (const id of ["outageHours", "travelHours"]) {
    $(id).addEventListener("input", (e) => {
      state[id] = e.target.value === "" ? null : Number(e.target.value);
      changed();
    });
  }
  $("now").onclick = () => { state.start = localStamp(new Date()); renderInputs(); changed(); };
  $("clear").onclick = () => {
    state = { start: localStamp(new Date()), outageHours: 24, travelHours: 1, devices: [], batteries: [], contacts: "" };
    renderInputs();
    changed();
  };
  $("addDevice").append(h("option", { textContent: "Choose…", value: "" }),
    ...DEVICES.map((d, i) => h("option", { textContent: d.name, value: i })));
  $("addDevice").onchange = (e) => {
    if (e.target.value === "") return;
    state.devices.push({ ...DEVICES[e.target.value] });
    e.target.value = "";
    renderInputs();
    changed();
  };
  $("addBattery").onclick = () => {
    state.batteries.push({ name: "Power station", ratedWh: null, maxWatts: null, chargePct: 100 });
    renderInputs();
    changed();
  };
  $("print").onclick = () => window.print();
  $("cylSize").append(...Object.keys(CYLINDERS).map((s) => h("option", { textContent: s, selected: s === "E" })));
  for (const id of ["cylSize", "cylPsi", "cylFlow"]) $(id).addEventListener("input", renderCylinder);

  renderInputs();
  renderAnswer();
  renderCylinder();
  setInterval(renderAnswer, 60e3); // "Leave by" must turn into "Leave now" on its own
})();
