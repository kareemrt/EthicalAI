"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { COLUMNS, parse, parseLead, plan, letter } = require("./core.js");
const SAMPLE = require("./sample.js");

/* Rows are "outlet,area,use,people,date,hours,fix,first,flush". */
const read = rows => parse([COLUMNS.join(","), ...rows].join("\n"));
const make = (rows, limit = 5) => {
  const { outlets, errors } = read(rows);
  assert.deepEqual(errors, []);
  return plan(outlets, limit);
};
const one = (rows, limit) => make(rows, limit).list[0];
const A = "A,Hall,drink,10,";

test("reads lead results without guessing", () => {
  assert.deepEqual(parseLead("7.5"), { ppb: 7.5, below: false });
  assert.deepEqual(parseLead("<1 ppb"), { ppb: 1, below: true });
  assert.deepEqual(parseLead("0.015 mg/L"), { ppb: 15, below: false });
  assert.equal(parseLead(" "), null);
  for (const bad of ["ND", "0", "0.015", "-3", "1e3", "high"]) assert.throws(() => parseLead(bad), undefined, bad);
});

test("a bad row is reported, never skipped", () => {
  for (const row of [A + "2026-02-30,12,,3,", A + ",12,,3,", A + "2026-01-01,12,magic,3,", "A,Hall,swim,1,,,,,",
    ",Hall,drink,1,,,,,", A + "2026-01-01,-2,,3,", A + "2026-01-01,12,,3,,extra"])
    assert.equal(read([row]).errors.length, 1, row);
  assert.match(parse("outlet,area\n").errors[0], /Missing column/);
  assert.match(read([]).errors[0], /No outlets/);
});

test("reads quotes, a byte-order mark, Windows lines and US dates", () => {
  const { outlets, errors } = parse("\uFEFF" + COLUMNS.join(",") + '\r\n"Sink, ""old""",Hall,drink,5,1/9/2026,12,,3,\r\n');
  assert.deepEqual(errors, []);
  assert.equal(outlets[0].name, 'Sink, "old"');
  assert.equal(outlets[0].visits[0].date, "2026-01-09");
});

test("the limit itself passes; anything over fails", () => {
  assert.equal(one([A + "2026-01-01,12,,5,"]).status, "low");
  assert.equal(one([A + "2026-01-01,12,,5.1,"]).status, "high");
});

test("locates the lead from first draw and flush", () => {
  const source = (first, flush) => one([A + `2026-01-01,12,,${first},${flush}`]).source;
  assert.equal(source(18, "<1"), "fixture");
  assert.equal(source(7.5, 6.8), "pipes");
  assert.equal(source(22, 9), "both");
  assert.equal(source(3, 9), "pipes");
  assert.equal(source(18, ""), "unknown");
  assert.equal(source(18, "<10"), "unknown");
});

test("a lucky low sample does not clear a high tap", () => {
  assert.equal(one([A + "2026-01-01,12,,18,", A + "2026-02-01,12,,1,"]).status, "high");
});

test("a fix clears a tap only once a later sample is low", () => {
  const before = A + "2026-01-01,12,,18,1";
  const waiting = one([before, A + "2026-02-01,,fixture,,"]);
  assert.equal(waiting.status, "retest");
  assert.equal(waiting.keepOff, true);
  assert.equal(one([before, A + "2026-02-01,,fixture,,", A + "2026-02-08,12,,1,"]).status, "low");
  assert.equal(one([before, A + "2026-02-01,12,fixture,9,"]).status, "high");
});

test("row order in the file does not matter", () => {
  assert.equal(one([A + "2026-02-01,12,fixture,1,", A + "2026-01-01,12,,18,1"]).status, "low");
});

test("a new fixture does not clear lead in the pipes, but a filter can", () => {
  const before = A + "2026-01-01,12,,18,9";
  assert.equal(one([before, A + "2026-02-01,12,fixture,1,"]).status, "retest");
  assert.equal(one([before, A + "2026-02-01,12,fixture,1,2"]).status, "low");
  assert.equal(one([before, A + "2026-02-01,12,filter,1,"]).status, "low");
});

test("routine cleaning does not reopen a problem that was fixed", () => {
  const fixed = [A + "2026-01-01,12,,18,9", A + "2026-02-01,12,filter,1,"];
  assert.equal(one([...fixed, A + "2026-03-01,12,aerator,1,"]).status, "low");
  assert.equal(one([...fixed, A + "2026-03-01,,aerator,,"]).keepOff, false);
});

test("two fixes without a good result keep a tap off", () => {
  const o = one([A + "2026-01-01,12,,18,9", A + "2026-02-01,,fixture,,", A + "2026-03-01,12,aerator,1,"]);
  assert.equal(o.status, "retest");
  assert.equal(o.keepOff, true);
});

test("advice moves on when a fix has already failed", () => {
  const next = fix => one([A + "2026-01-01,12,,18,1", A + `2026-02-01,12,${fix},9,1`]).next;
  assert.match(next("aerator"), /^Replace the fixture/);
  assert.match(next("fixture"), /^Fit a filter/);
  assert.match(next("filter"), /^Check that the filter/);
});

test("weak evidence cannot clear a tap", () => {
  assert.equal(one([A + "2026-01-01,3,,2,"]).status, "retest");       // water sat too briefly
  assert.equal(one([A + "2026-01-01,3,,9,"]).status, "high");         // but a high still counts
  assert.equal(one([A + "2026-01-01,12,,<10,"]).status, "retest");    // lab not sensitive enough
  assert.equal(one([A + "2026-01-01,12,,<10,"], 10).status, "low");
  assert.equal(one([A + "2026-01-01,12,,,2"]).status, "retest");      // flush only
  assert.equal(one([A + ",,,,"]).status, "untested");
});

test("areas with no cleared drinking tap are fixed first", () => {
  const p = make(["Busy,East,drink,500,2026-01-01,12,,50,1", "Spare,East,drink,5,2026-01-01,12,,1,",
    "Only,West,drink,5,2026-01-01,12,,6,1", "Basin,West,wash,900,2026-01-01,12,,90,1"]);
  assert.deepEqual(p.list.map(o => o.name), ["Only", "Busy", "Basin", "Spare"]);
  assert.deepEqual(p.areas.filter(a => a.dry).map(a => a.name), ["West"]);
});

test("spots shared pipes and whole-building lead", () => {
  const hall = [A + "2026-01-01,12,,9,8", "B,Hall,drink,10,2026-01-01,12,,9,8"];
  assert.deepEqual(make(hall).areas[0].sharedPipe, ["A", "B"]);
  assert.equal(make(hall).wholeBuilding, false);
  assert.equal(make([...hall, "C,Gym,drink,10,2026-01-01,12,,9,8"]).wholeBuilding, true);
  assert.equal(make([...hall, "C,Gym,drink,10,2026-01-01,12,,9,1"]).wholeBuilding, false);
});

test("the example covers every status and its letter leaves claims to confirm", () => {
  const { outlets, errors } = parse(SAMPLE);
  assert.deepEqual(errors, []);
  const p = plan(outlets, 5);
  assert.deepEqual(p.counts, { high: 6, retest: 2, untested: 1, low: 4 });
  assert.equal(p.list[0].name, "Fountain W1");
  assert.match(letter(p), /CONFIRM BEFORE SENDING/);
  assert.match(letter(p), /Fountain W1, West wing: 22 ppb/);
});
