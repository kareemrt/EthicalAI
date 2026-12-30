/* firstdraw page: wires the inputs to core.js and draws the report. */
(function () {
  "use strict";
  const { COLUMNS, parse, plan, letter, show, isHigh } = Firstdraw;
  const $ = id => document.getElementById(id);
  const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
  const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

  const STATUS = {
    high: ["▲", "Over limit"], retest: ["↻", "Retest"], untested: ["?", "Not tested"], low: ["✓", "At or under limit"],
  };
  const SOURCE = { fixture: "Fixture", pipes: "Pipes", both: "Fixture and pipes", unknown: "Not known yet" };
  const badge = s => `<span class="badge ${s}"><i aria-hidden="true">${STATUS[s][0]}</i>${STATUS[s][1]}</span>`;

  function headline(p) {
    const { high, retest, untested, low } = p.counts;
    if (high) return `${plural(high, "tap is", "taps are")} over ${p.limit} ppb. Start with ${p.list[0].name}.`;
    if (retest + untested) return `No tap is known to be over ${p.limit} ppb, but ${plural(retest + untested, "is", "are")} not cleared.`;
    return `${low === 1 ? "The tap is" : `All ${low} taps are`} at or under ${p.limit} ppb.`;
  }

  function clues(p) {
    const out = p.areas.filter(a => a.dry).map(a =>
      `<b>${esc(a.name)}</b> has no cleared drinking tap. Bring in water until one is cleared.`);
    if (p.wholeBuilding) out.push("<b>Every flushed tap is high.</b> The lead may enter from the service line. Call your water utility.");
    else for (const a of p.areas) if (a.sharedPipe.length > 1)
      out.push(`<b>${a.sharedPipe.map(esc).join(" and ")}</b> both draw lead from the pipes in ${esc(a.name)}. Have a plumber check for one shared source.`
        .replace("both draw", a.sharedPipe.length > 2 ? "all draw" : "both draw"));
    if (p.noHours) out.push(`${plural(p.noHours, "tap has", "taps have")} no record of how long the water sat. Low results only count after at least 8 hours.`);
    return out.length ? `<ul class="clues">${out.map(c => `<li>${c}</li>`).join("")}</ul>` : "";
  }

  function todo(p) {
    const jobs = p.list.filter(o => o.status !== "low");
    if (!jobs.length) return "";
    return `<h2>What to do, in order</h2><ol class="jobs">${jobs.map(o => `<li>
      <div class="job-head"><b>${esc(o.name)}</b> <span class="muted">${esc(o.area)}</span> ${badge(o.status)}</div>
      <p><b>Now:</b> ${o.now}</p><p><b>Next:</b> ${o.next}</p>
      ${o.reason ? `<p class="muted">${esc(o.reason)}</p>` : ""}</li>`).join("")}</ol>`;
  }

  /* Dot plot, log scale. Hollow dot = the lab only knows it is below this value. */
  function chart(p) {
    const rows = p.list.filter(o => o.first || o.flush)
      .sort((a, b) => Math.max(b.first?.ppb || 0, b.flush?.ppb || 0) - Math.max(a.first?.ppb || 0, a.flush?.ppb || 0));
    if (!rows.length) return "";
    const W = 760, LEFT = 150, RIGHT = 24, TOP = 34, ROW = 28, H = TOP + rows.length * ROW + 30;
    const all = rows.flatMap(o => [o.first, o.flush]).filter(Boolean).map(r => r.ppb).concat(p.limit);
    const lo = Math.min(0.5, ...all.map(v => v * 0.8)), hi = Math.max(...all) * 1.3;
    const x = v => LEFT + (W - LEFT - RIGHT) * Math.log(v / lo) / Math.log(hi / lo);
    const ticks = [0.1, 1, 10, 100, 1000, 10000].flatMap(t => [t, t * 2, t * 5]).filter(t => t >= lo && t <= hi)
      .filter((t, _, a) => a.length < 9 || /^0?\.?0*1/.test(String(t)));
    const bottom = TOP + rows.length * ROW;
    const dot = (r, cls, y) => r ? `<circle class="${cls}${r.below ? " below" : ""}" cx="${x(r.ppb)}" cy="${y}" r="5.5"/>` : "";
    const short = s => s.length > 20 ? s.slice(0, 19) + "…" : s;

    return `<h2>Lead at each tap</h2>
    <p class="legend"><span><i class="key first"></i>First draw (fixture)</span><span><i class="key flush"></i>After 30 seconds (pipes)</span><span><i class="key hollow"></i>Hollow: below what the lab can measure</span></p>
    <div class="scroll"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Lead in ppb at each tap, log scale. The table below has every value.">
      ${ticks.map(t => `<line class="grid" x1="${x(t)}" x2="${x(t)}" y1="${TOP}" y2="${bottom}"/><text class="tick" x="${x(t)}" y="${bottom + 18}">${t}</text>`).join("")}
      <text class="tick end" x="${LEFT - 14}" y="${bottom + 18}">ppb, log scale</text>
      ${rows.map((o, i) => {
        const y = TOP + (i + 0.5) * ROW;
        const tip = `${o.name}: first draw ${show(o.first)} ppb, after 30 s ${show(o.flush)} ppb. Limit ${p.limit}.`;
        return `<g class="row" tabindex="0" aria-label="${esc(tip)}" data-tip="${esc(tip)}">
          <rect x="0" y="${y - ROW / 2}" width="${W}" height="${ROW}"/>
          <text class="name" x="${LEFT - 14}" y="${y + 4}">${esc(short(o.name))}</text>
          ${o.first && o.flush ? `<line class="link" x1="${x(o.first.ppb)}" x2="${x(o.flush.ppb)}" y1="${y}" y2="${y}"/>` : ""}
          ${dot(o.flush, "flush", y)}${dot(o.first, "first", y)}</g>`;
      }).join("")}
      <line class="limit" x1="${x(p.limit)}" x2="${x(p.limit)}" y1="${TOP - 8}" y2="${bottom}"/>
      <text class="limit-name" x="${x(p.limit)}" y="${TOP - 14}">Limit ${p.limit} ppb</text>
    </svg></div>`;
  }

  function table(p) {
    const cell = r => `<td class="num">${isHigh(r, p.limit) ? `<b>${show(r)}</b>` : show(r)}</td>`;
    return `<h2>Every tap</h2><div class="scroll"><table>
      <thead><tr><th>Tap</th><th>Area</th><th>Use</th><th class="num">People a day</th><th class="num">First draw</th><th class="num">After 30 s</th><th>Status</th><th>Lead from</th></tr></thead>
      <tbody>${p.list.map(o => `<tr><td>${esc(o.name)}</td><td>${esc(o.area)}</td><td>${o.use}</td>
        <td class="num">${o.people ?? "–"}</td>${cell(o.first)}${cell(o.flush)}<td>${badge(o.status)}</td><td>${SOURCE[o.source] || "–"}</td></tr>`).join("")}</tbody>
    </table></div><p class="muted">Highest results in ppb since the last logged fix.</p>`;
  }

  function render() {
    const { outlets, errors } = parse($("csv").value);
    $("errors").innerHTML = errors.length
      ? `<b>Fix these rows to see the plan. None are skipped, because a skipped row could hide a bad tap.</b><ul>${errors.map(e => `<li>${esc(e)}</li>`).join("")}</ul>` : "";
    if (errors.length) { $("report").innerHTML = ""; return; }

    const p = plan(outlets, Number($("limit").value));
    $("report").innerHTML = `
      <p class="headline">${esc(headline(p))}</p>
      <div class="tiles">${Object.keys(STATUS).map(s => `<div>${badge(s)}<strong>${p.counts[s]}</strong></div>`).join("")}</div>
      ${clues(p)}${todo(p)}${chart(p)}${table(p)}
      <section class="letter"><h2>Letter to families</h2><p class="muted">A draft. Fill in and confirm everything in [brackets].</p>
      <pre>${esc(letter(p))}</pre></section>`;
  }

  // ---------- Events ----------

  function load(text) { $("csv").value = text; render(); }

  $("csv").addEventListener("input", render);
  $("limit").addEventListener("change", render);
  $("print").addEventListener("click", () => window.print());
  $("sample").addEventListener("click", () => load(SAMPLE));
  $("blank").addEventListener("click", () => {
    document.querySelector("details").open = true;
    load(COLUMNS.join(",") + "\n");
    $("csv").focus();
  });
  $("file").addEventListener("change", async e => {
    const file = e.target.files[0];
    if (file) load(await file.text());
    e.target.value = ""; // so the same file can be opened again after an edit
  });

  const tip = $("tip");
  const showTip = e => {
    const row = e.target.closest?.(".row");
    tip.hidden = !row;
    if (!row) return;
    tip.textContent = row.dataset.tip;
    const box = row.getBoundingClientRect();
    const left = e.clientX ?? box.left + 150;
    tip.style.left = Math.max(8, Math.min(left + 12, innerWidth - tip.offsetWidth - 8)) + "px";
    tip.style.top = box.bottom + 4 + "px";
  };
  document.addEventListener("pointermove", showTip);
  document.addEventListener("focusin", showTip);
  document.addEventListener("scroll", () => { tip.hidden = true; }, true);

  load(SAMPLE);
})();
