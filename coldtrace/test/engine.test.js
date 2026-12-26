"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const C = require("../engine.js");
const demo = require("../demo.js");

const START = C.parseTime("2026-03-01 00:00");
const steady = (celsius, days) => Array.from({ length: days * 144 + 1 }, (_, i) => ({ t: START + i * 10 * C.MIN, c: celsius }));
const batch = (extra) => C.toBatch({ vaccine: "X", doses: "10", vvm: "VVM14", freeze: "shake", arrived: "", used_before: "", expires: "", ...extra }, 1);

test("reproduces every point in WHO's table", () => {
  for (const [type, points] of Object.entries(C.VVM))
    for (const [c, days] of points) assert.ok(Math.abs(C.daysToDiscard(type, c) / days - 1) < 1e-9, `${type} at ${c}`);
});

test("warmer always means a shorter life", () => {
  for (const type of Object.keys(C.VVM))
    for (let c = -20; c < 60; c++) assert.ok(C.daysToDiscard(type, c + 1) < C.daysToDiscard(type, c), `${type} at ${c}`);
});

test("14 days at 37 °C uses up a VVM14, and earlier heat counts", () => {
  assert.ok(Math.abs(C.heatUsed("VVM14", steady(37, 14)) - 1) < 1e-9);
  assert.equal(C.assess(batch({}), steady(37, 13)).status, "first");
  assert.equal(C.assess(batch({ used_before: "10" }), steady(37, 13)).status, "hold");
});

test("one reading below zero is enough, and the action depends on the vaccine", () => {
  const log = steady(5, 2);
  log[50].c = -0.1;
  assert.equal(C.assess(batch({ freeze: "shake" }), log).status, "shake");
  assert.equal(C.assess(batch({ freeze: "hold" }), log).status, "hold");
  assert.equal(C.assess(batch({ freeze: "ok" }), log).status, "keep");
  assert.equal(C.assess(batch({ arrived: "2026-03-02" }), log).status, "keep", "arrived after the freeze");
});

test("missing information is never reported as fine", () => {
  const log = steady(5, 2);
  assert.equal(C.assess(batch({ vvm: "" }), log).status, "unsure");
  assert.equal(C.assess(batch({ freeze: "" }), log).status, "unsure");
  assert.equal(C.assess(batch({}), log.filter((_, i) => i < 50 || i > 80)).status, "unsure");
  assert.equal(C.assess(batch({ arrived: "2026-02-20" }), log).status, "unsure", "in the fridge before the log");
  assert.equal(C.assess(batch({ arrived: "2026-03-09" }), log).status, "unsure", "arrived after the log");
});

test("expiry date covers the whole printed day", () => {
  const log = steady(5, 2).slice(0, -1); // ends 2026-03-02 23:50
  assert.equal(C.assess(batch({ expires: "2026-03-02" }), log).status, "keep");
  assert.equal(C.assess(batch({ expires: "2026-03-01" }), log).status, "stop");
});

test("reads common logger exports", () => {
  const same = (text) => assert.deepEqual(C.parseLog(text).readings,
    [{ t: START, c: 4.5 }, { t: START + 10 * C.MIN, c: 5 }]);
  same("time,temp_c\n2026-03-01 00:00,4.5\n2026-03-01 00:10,5");
  same("Device;ABC\n\nTimestamp;Temperature\n2026-03-01T00:00:00;4,5\n2026-03-01T00:10:00;5,0");
  same('Date,Time,"Temp (°C)"\n2026-03-01,00:10,5\n2026-03-01,00:00,4.5');
  const f = C.parseLog("time,temp °F\n2026-03-01 00:00,32\n2026-03-01 00:10,50");
  assert.deepEqual(f.readings.map((r) => Math.round(r.c)), [0, 10]);
});

test("refuses to guess", () => {
  assert.throws(() => C.parseLog("time,temp\n03/04/2026 00:00,5\n03/04/2026 00:10,5"), /2026-01-31/);
  assert.throws(() => C.parseLog("date,temp\n2026-03-01,5\n2026-03-02,5"), /usable/);
  assert.throws(() => batch({ vvm: "VVM9" }), /unknown VVM/);
  assert.throws(() => batch({ freeze: "maybe" }), /freeze must be/);
  assert.throws(() => batch({ arrived: "2026-02-30" }), /arrived/);
});

test("sensor faults become gaps, not temperatures", () => {
  const log = C.parseLog("time,temp\n2026-03-01 00:00,5\n2026-03-01 00:10,-127\n2026-03-01 00:20,\n2026-03-01 00:30,ERR\n2026-03-01 00:40,5");
  assert.equal(log.skipped, 3);
  assert.equal(C.fridgeSummary(log.readings).min.c, 5);
});

test("the example in the README holds", () => {
  const { readings } = C.parseLog(demo.log());
  const got = C.assessAll(C.parseStock(demo.stock), readings).map((r) => [r.batch.vaccine, r.status, Math.round(r.used * 100)]);
  assert.deepEqual(got, [
    ["Inactivated polio", "hold", 14], ["Pentavalent", "shake", 10], ["Hepatitis B", "shake", 7], ["Oral polio", "first", 43],
    ["Measles-rubella", "keep", 10], ["BCG", "keep", 10], ["Hepatitis B (new)", "keep", 0],
  ]);
});
