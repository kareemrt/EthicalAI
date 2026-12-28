// Run with: node --test
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { RULES } = require("./rules.js");
const { parseLog, analyse, letter } = require("./core.js");
const { sampleLogs } = require("./sample.js");

// A log of constant temperature, one reading every `step` minutes.
const flat = (start, hours, f, step = 15) =>
  Array.from({ length: hours * 60 / step + 1 }, (_, i) => ({ t: Date.parse(start + "Z") + i * step * 60e3, f }));

test("reads common date formats, units and columns", () => {
  const first = csv => parseLog(csv).readings[0];
  const t = Date.UTC(2026, 11, 13, 21, 5);
  for (const csv of [
    "Timestamp,Humidity,Temperature_Fahrenheit\n2026-12-13 21:05:00,40,60\n2026-12-13 21:06:00,40,60",
    "Time;Temp °C\n2026-12-13T21:05;15.5555556\n2026-12-13T21:06;15.5",
    "\"Date\",\"Time\",\"Dew Point (°F)\",\"Temperature (°F)\"\n12/13/2026,9:05 PM,40,60\n12/13/2026,9:06 PM,40,60",
    "Date Time,Temperature F\n13/12/2026 21:05,60\n13/12/2026 21:06,60",
    "timezone,elevation\nEST,10\n\ntime,temperature_2m (°F)\n2026-12-13T21:05,60\n2026-12-13T21:06,60",
  ]) {
    assert.equal(first(csv).t, t, csv);
    assert.ok(Math.abs(first(csv).f - 60) < 0.01, csv);
  }
});

test("refuses UTC times and unlabelled outdoor units; drops faulty readings", () => {
  assert.throws(() => parseLog("Time,Temp F\n2026-12-01T03:00:00Z,60\n2026-12-01T04:00:00Z,60"), /UTC/);
  assert.throws(() => parseLog("Time,Temp\n2026-12-01 03:00,30\n2026-12-01 04:00,30", { indoor: false }), /unit/);
  assert.throws(() => parseLog("hello"), /header/);
  const log = parseLog("Time,Temp F\n2026-12-01 03:00,60\n2026-12-01 03:15,-40\n2026-13-01 03:20,60\n2026-12-01 03:30,60");
  assert.equal(log.readings.length, 2);
  assert.equal(log.skipped, 2);
});

test("each place applies its own limit on each side of the day/night switch", () => {
  const cases = [
    ["nyc", "05:30", "06:00"], ["chicago", "08:00", "08:30"], ["massachusetts", "06:30", "07:00"],
  ];
  for (const [id, , switchAt] of cases) {
    const rule = RULES[id], f = (rule.day.limit + rule.night.limit) / 2 - 0.5; // legal by night, not by day
    const outdoor = flat("2026-12-01T00:00", 24, 30, 60);
    const [e] = analyse(flat("2026-12-01T03:00", 8, f), rule, { outdoor, margin: 0 }).episodes;
    assert.equal(new Date(e.from).toISOString().slice(11, 16), switchAt, id);
  }
});

test("a reading exactly at the limit, or inside the sensor margin, is not a breach", () => {
  assert.equal(analyse(flat("2026-12-01T00:00", 5, 62), RULES.nyc, { margin: 0 }).episodes.length, 0);
  assert.equal(analyse(flat("2026-12-01T00:00", 5, 61), RULES.nyc).episodes.length, 0);
  assert.equal(analyse(flat("2026-12-01T00:00", 5, 60.9), RULES.nyc).episodes.length, 1);
});

test("NYC daytime needs outdoor temperature: missing is unknown, mild is exempt", () => {
  const room = flat("2026-12-01T10:00", 4, 60);
  const missing = analyse(room, RULES.nyc);
  assert.equal(missing.episodes.length, 0);
  assert.equal(missing.unknownHours, 4);
  const mild = analyse(room, RULES.nyc, { outdoor: flat("2026-12-01T09:00", 6, 55, 60) });
  assert.equal(mild.episodes.length + mild.unknownHours, 0);
  assert.equal(analyse(room, RULES.nyc, { outdoor: flat("2026-12-01T09:00", 6, 54.9, 60) }).coldHours, 4);
});

test("gaps, short dips and the off-season never count as cold", () => {
  const gap = [...flat("2026-12-01T00:00", 0.75, 50), ...flat("2026-12-01T03:00", 0.75, 50)];
  assert.equal(analyse(gap, RULES.nyc).episodes.length, 0);
  assert.equal(analyse(flat("2026-07-01T00:00", 5, 50), RULES.nyc).episodes.length, 0);
  // The clock jumping forward in March must not add an hour that never happened.
  const spring = flat("2027-03-14T00:00", 1.75, 50).concat(flat("2027-03-14T03:00", 1.75, 50));
  assert.equal(analyse(spring, RULES.nyc).coldHours, 3.5);
});

test("a multi-day outage counts every day it touches for an hour or more", () => {
  const r = analyse(flat("2026-12-01T20:00", 48, 50), RULES.massachusetts);
  assert.equal(r.episodes.length, 1);
  assert.equal(r.coldDays, 3);
});

test("the demo suggests the small hours for an inspection, and the letter matches", () => {
  const { indoor, outdoor } = sampleLogs();
  const r = analyse(parseLog(indoor).readings, RULES.nyc, { outdoor: parseLog(outdoor, { indoor: false }).readings });
  assert.ok(r.bestAny.from < 6 && r.bestAny.rate > 0.5);
  assert.ok(r.bestDaytime.rate < 0.3);
  assert.equal(r.daytimeLegal, true);
  assert.equal(analyse(parseLog(indoor).readings, RULES.nyc).daytimeLegal, false); // unproven is not legal
  const text = letter(r, RULES.nyc);
  assert.match(text, new RegExp(`${r.episodes.length} periods`));
  assert.doesNotMatch(text, /NaN|undefined/);
});
