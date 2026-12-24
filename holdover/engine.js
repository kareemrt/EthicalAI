// Holdover engine: how long will backup power last, what should be unplugged,
// and when is it time to leave? Pure functions: no DOM, network or clock.
//
// device  { name, watts, startWatts?, critical, from?, to?, backupHours? }
//         from/to are hours of day (0-24); equal or missing means "always needed".
// battery { name, ratedWh, maxWatts, chargePct? }
(function (root) {
  "use strict";

  const ASSUMPTIONS = Object.freeze({
    usable: 0.8,       // share of the rated Wh that reaches the socket
    overheadWatts: 10, // burned by a battery's inverter whenever it is running
    margin: 0.8,       // plan on only this share of the calculated runtime
    stepHours: 1 / 12, // 5-minute simulation steps
    horizonHours: 168, // look at most one week ahead
  });

  // Litres per psi for US cylinder sizes, and the pressure treated as empty.
  const CYLINDERS = Object.freeze({ D: 0.16, E: 0.28, M: 1.56 });
  const RESIDUAL_PSI = 200;

  function cylinderHours(size, psi, litresPerMinute) {
    const factor = CYLINDERS[size];
    if (!factor || !(psi >= 0) || !(litresPerMinute > 0)) return NaN;
    return (Math.max(0, psi - RESIDUAL_PSI) * factor) / litresPerMinute / 60;
  }

  /** Reasons this input can't be trusted. A wrong answer is worse than none. */
  function problems({ devices, batteries, outageHours, travelHours }) {
    const found = [];
    const check = (ok, text) => ok || found.push(text);
    const inRange = (n, lo, hi) => Number.isFinite(n) && n >= lo && n <= hi;

    check(devices.some((d) => d.critical), "Mark at least one device as “can’t go without”.");
    check(inRange(outageHours, 0.25, ASSUMPTIONS.horizonHours * ASSUMPTIONS.margin),
      "Expected outage must be between 0.25 and 134 hours.");
    check(inRange(travelHours, 0, 48), "Travel time must be between 0 and 48 hours.");
    for (const d of devices) {
      check(inRange(d.watts, 0.1, 20000), `${d.name}: enter its watts.`);
      check(d.startWatts == null || inRange(d.startWatts, 0, 60000), `${d.name}: check its starting watts.`);
      check(d.backupHours == null || inRange(d.backupHours, 0, 1000), `${d.name}: check its own backup hours.`);
      check([d.from, d.to].every((h) => h == null || inRange(h, 0, 24)), `${d.name}: check the hours it is needed.`);
    }
    for (const b of batteries) {
      check(inRange(b.ratedWh, 0, 1e6), `${b.name}: enter its capacity in Wh.`);
      check(inRange(b.maxWatts, 0.1, 1e5), `${b.name}: enter its maximum output in watts.`);
      check(b.chargePct == null || inRange(b.chargePct, 0, 100), `${b.name}: charge must be 0 to 100%.`);
    }
    return found;
  }

  const startWatts = (d) => Math.max(d.watts, d.startWatts || 0);

  function isNeeded({ from, to }, hour) {
    if (from == null || to == null || from % 24 === to % 24) return true;
    return from < to ? hour >= from && hour < to : hour >= from || hour < to;
  }

  /**
   * Run the outage step by step. Critical devices choose a battery first; a
   * device's own backup (cylinder, internal battery) is saved for last, because
   * it is what someone can carry out of the door.
   * Returns, per device: { device, lasts, states } where `lasts` is the hour it
   * is first left without power and `states` holds one entry per step:
   * "battery" | "backup" | "idle" | "off".
   */
  function simulate(devices, batteries, startHour) {
    const { usable, overheadWatts, stepHours, horizonHours } = ASSUMPTIONS;
    const steps = Math.round(horizonHours / stepHours);
    const cells = batteries
      .map((b) => ({ maxWatts: b.maxWatts, wh: b.ratedWh * usable * ((b.chargePct ?? 100) / 100) }))
      .sort((a, b) => a.maxWatts - b.maxWatts); // keep the powerful ones free for heavy loads
    const runs = [...devices]
      .sort((a, b) => Number(!!b.critical) - Number(!!a.critical))
      .map((device) => ({
        device, lasts: horizonHours, states: [], cell: null,
        backupSteps: Math.floor((device.backupHours || 0) / stepHours + 1e-9),
      }));

    for (let i = 0; i < steps; i++) {
      const hour = (startHour + i * stepHours) % 24;
      for (const c of cells) c.load = 0;

      for (const run of runs) {
        const { device } = run;
        if (!isNeeded(device, hour)) { run.states.push("idle"); continue; }

        const cost = (c) => (device.watts + (c.load ? 0 : overheadWatts)) * stepHours;
        const canPower = (c) => c.load + startWatts(device) <= c.maxWatts && c.wh >= cost(c);
        const cell = run.cell && canPower(run.cell) ? run.cell : cells.find(canPower);
        if (cell) {
          cell.wh -= cost(cell);
          cell.load += device.watts;
          run.cell = cell;
          run.states.push("battery");
        } else if (run.backupSteps > 0) {
          run.backupSteps--;
          run.states.push("backup");
        } else {
          if (run.lasts === horizonHours) run.lasts = i * stepHours;
          run.states.push("off");
        }
      }
    }
    return runs.map(({ device, lasts, states }) => ({ device, lasts, states }));
  }

  /** Hours until the first critical device goes without power. */
  const lifeline = (runs) => Math.min(...runs.filter((r) => r.device.critical).map((r) => r.lasts));

  /** Smallest extra battery (rated Wh, rounded up to 50) that covers the outage. */
  function extraWhNeeded(critical, batteries, startHour, targetHours) {
    const covers = (wh) => lifeline(simulate(critical,
      [...batteries, { ratedWh: wh, maxWatts: Infinity }], startHour)) >= targetHours;
    let lo = 0, hi = 500;
    while (!covers(hi)) { lo = hi; hi *= 2; if (hi > 1e6) return null; }
    while (hi - lo > 50) {
      const mid = (lo + hi) / 2;
      if (covers(mid)) hi = mid; else lo = mid;
    }
    return Math.ceil(hi / 50) * 50;
  }

  /** The full answer. Throws if `problems(input)` is not empty. */
  function plan(input) {
    const issues = problems(input);
    if (issues.length) throw new Error(issues.join(" "));

    const { devices, batteries, startHour, outageHours, travelHours } = input;
    const { margin, horizonHours } = ASSUMPTIONS;
    const run = (list) => simulate(list, batteries, startHour);
    const target = outageHours / margin;
    const critical = devices.filter((d) => d.critical);
    const extras = devices.filter((d) => !d.critical);

    const everythingOn = lifeline(run(devices));
    const criticalOnly = lifeline(run(critical));
    const covered = criticalOnly >= target;

    // Keep extras, in list order, only while the critical devices stay covered.
    const kept = [];
    if (covered) {
      for (const d of extras) if (lifeline(run([...critical, ...kept, d])) >= target) kept.push(d);
    }
    const runs = run([...critical, ...kept]);
    const lasts = lifeline(runs);

    return {
      covered, everythingOn, criticalOnly, lasts, runs,
      safeHours: lasts * margin,
      leaveIn: Math.max(0, lasts * margin - travelHours),
      capped: lasts >= horizonHours,
      extras: extras.map((device) => ({
        device,
        keep: kept.includes(device),
        costHours: Math.max(0, criticalOnly - lifeline(run([...critical, device]))),
      })),
      tooBig: devices.filter((d) => !batteries.some((b) => b.maxWatts >= startWatts(d))),
      extraWh: covered ? 0 : extraWhNeeded(critical, batteries, startHour, target),
    };
  }

  const api = { ASSUMPTIONS, CYLINDERS, RESIDUAL_PSI, cylinderHours, problems, simulate, lifeline, plan };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.Holdover = api;
})(typeof self === "undefined" ? this : self);
