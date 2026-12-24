"use strict";
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { cylinderHours, problems, simulate, lifeline, plan } = require("../engine.js");
const { EXAMPLE } = require("../presets.js");

const oxygen = { name: "Oxygen", watts: 90, critical: true };
const pack = { name: "Pack", ratedWh: 1000, maxWatts: 500 }; // 800 Wh usable
const near = (actual, expected, tolerance = 0.09) =>
  assert.ok(Math.abs(actual - expected) <= tolerance, `${actual} is not close to ${expected}`);
const ask = (over) => ({
  devices: [oxygen], batteries: [pack], startHour: 0, outageHours: 4, travelHours: 1, ...over,
});

test("runtime takes off losses and inverter overhead", () => {
  near(lifeline(simulate([oxygen], [pack], 0)), 8); // 800 / (90 + 10)
});

test("charge at the start scales runtime", () => {
  near(lifeline(simulate([oxygen], [{ ...pack, chargePct: 50 }], 0)), 4);
});

test("two devices on one battery share its overhead", () => {
  near(lifeline(simulate([oxygen, { name: "Fan", watts: 100 }], [pack], 0)), 4); // 800 / 200
});

test("batteries are used one after another", () => {
  near(lifeline(simulate([oxygen], [pack, pack], 0)), 16, 0.17); // each battery may lose its last 5-minute step
});

test("a device's own backup is used last and extends its time", () => {
  const [run] = simulate([{ ...oxygen, backupHours: 3 }], [pack], 0);
  near(run.lasts, 11);
  assert.equal(run.states[0], "battery");
  assert.deepEqual([...new Set(run.states)], ["battery", "backup", "off"]);
});

test("a battery that can't start a device doesn't count", () => {
  const surge = { ...oxygen, startWatts: 600 };
  assert.equal(lifeline(simulate([surge], [pack], 0)), 0);
  assert.deepEqual(plan(ask({ devices: [surge] })).tooBig, [surge]);
});

test("critical devices get the limited output first, whatever the list order", () => {
  const heater = { name: "Heater", watts: 450 };
  const runs = simulate([heater, oxygen], [pack], 0);
  assert.equal(runs[0].device, oxygen);
  assert.equal(runs[1].lasts, 0);
  near(runs[0].lasts, 8);
});

test("night-only devices rest during the day, across midnight", () => {
  const cpap = { name: "CPAP", watts: 40, critical: true, from: 22, to: 6 };
  const [run] = simulate([cpap], [pack], 12); // 16 h of use: two nights exactly
  assert.equal(run.states[0], "idle");
  assert.equal(run.states[10 * 12], "battery"); // 22:00
  assert.equal(run.states[18 * 12], "idle");    // 06:00
  near(run.lasts, 58, 0.2);                     // fails at the start of night three
});

test("covered plan keeps extras only while essentials stay safe", () => {
  const p = plan(ask({ devices: [oxygen, { name: "Radio", watts: 5 }, { name: "Heater", watts: 300 }] }));
  assert.equal(p.covered, true);
  assert.deepEqual(p.extras.map((e) => e.keep), [true, false]);
  assert.ok(p.safeHours >= 4);
  assert.ok(p.extras[1].costHours > p.extras[0].costHours);
});

test("uncovered plan sheds every extra and leaves time to travel", () => {
  const p = plan(ask({ devices: [oxygen, { name: "Radio", watts: 5 }], outageHours: 24 }));
  assert.equal(p.covered, false);
  assert.equal(p.extras[0].keep, false);
  near(p.leaveIn, 8 * 0.8 - 1);
});

test("extraWh really is enough, and not wildly more than enough", () => {
  const input = ask({ outageHours: 24 });
  const { extraWh } = plan(input);
  const withExtra = (ratedWh) =>
    plan({ ...input, batteries: [pack, { name: "New", ratedWh, maxWatts: 1000 }] }).covered;
  assert.equal(withExtra(extraWh), true);
  assert.equal(withExtra(extraWh - 150), false);
});

test("no batteries means leave straight away", () => {
  const p = plan(ask({ batteries: [] }));
  assert.equal(p.lasts, 0);
  assert.equal(p.leaveIn, 0);
});

test("missing or impossible values are refused, not guessed", () => {
  for (const bad of [
    { devices: [{ ...oxygen, watts: null }] }, { devices: [{ ...oxygen, watts: 0 }] },
    { devices: [{ ...oxygen, critical: false }] }, { devices: [] },
    { devices: [{ ...oxygen, from: 30, to: 2 }] },
    { batteries: [{ ...pack, ratedWh: null }] }, { batteries: [{ ...pack, chargePct: 120 }] },
    { outageHours: null }, { travelHours: -1 },
  ]) {
    assert.ok(problems(ask(bad)).length, JSON.stringify(bad));
    assert.throws(() => plan(ask(bad)));
  }
  assert.deepEqual(problems(ask()), []);
});

test("cylinder time matches the published worked example", () => {
  near(cylinderHours("E", 1500, 2) * 60, 182, 0.01);
  assert.equal(cylinderHours("E", 150, 2), 0);
  assert.ok(Number.isNaN(cylinderHours("E", 1500, 0)));
  assert.ok(Number.isNaN(cylinderHours("Z", 1500, 2)));
});

test("adding load or removing capacity never extends the lifeline", () => {
  let seed = 7;
  const rand = (n) => (seed = (seed * 16807) % 2147483647) % n;
  for (let i = 0; i < 60; i++) {
    const devices = [{ ...oxygen, watts: 20 + rand(300) }];
    const batteries = [{ ratedWh: 200 + rand(2000), maxWatts: 400 + rand(1000) }];
    const extra = { name: "Extra", watts: 5 + rand(200) };
    const base = lifeline(simulate(devices, batteries, rand(24)));
    assert.ok(lifeline(simulate([...devices, extra], batteries, 0)) <= base);
    assert.ok(lifeline(simulate(devices, [...batteries, pack], 0)) >= base);
  }
});

test("the example household is valid and shows why unplugging matters", () => {
  const p = plan({ ...EXAMPLE, startHour: 17 });
  assert.ok(p.criticalOnly > p.everythingOn);
});
