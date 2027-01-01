const test = require("node:test");
const assert = require("node:assert/strict");
const Roster = require("../src/roster.js");

const now = Roster.parseTime("2027-01-15 13:00");
const read = (text) => Roster.read(text, now);

test("reads quoted cells, flags and Windows line endings", () => {
  const { people, problems } = read('\uFEFFname,born,exposed,flags\r\n"Diaz, ""Ana""",1994-05-02,2027-01-13 09:30,pregnant; healthworker\r\n');
  assert.deepEqual(problems, []);
  assert.equal(people[0].name, 'Diaz, "Ana"');
  assert.ok(people[0].pregnant && people[0].healthworker);
  assert.equal(people[0].lastExposed, people[0].exposed);
});

test("a bad row is reported with its line number and the rest still load", () => {
  const { people, problems } = read("name,born,exposed,flags\nA,1990-02-30,2027-01-13,\nB,1990-01-01,2027-01-13,\nC,1990-01-01,2027-01-20,\nD,1990-01-01,2027-01-13,pregnent");
  assert.deepEqual(people.map((p) => p.name), ["B"]);
  assert.equal(problems.length, 3);
  assert.match(problems[0], /^Row 2 \(A\).*born/);
  assert.match(problems[1], /future/);
  assert.match(problems[2], /pregnent/);
});

test("people share a call by household, then by phone, and otherwise not at all", () => {
  const { people } = read("name,household,phone,born,exposed\nA,Oak 1,1,1990-01-01,2027-01-13\nB,Oak 1,2,1990-01-01,2027-01-13\nC,,3,1990-01-01,2027-01-13\nD,,3,1990-01-01,2027-01-13\nE,,,1990-01-01,2027-01-13\nF,,,1990-01-01,2027-01-13");
  assert.equal(new Set(people.map((p) => p.household)).size, 4);
});

test("a missing column is explained", () => assert.match(read("name,born\nA,1990-01-01").problems[0], /exposed/));

test("exposure is checked against the infectious period", () => {
  const rash = Roster.parseTime("2027-01-14");
  const at = (text) => { const t = Roster.parseTime(text); return Roster.outsideInfectiousPeriod({ exposed: t, lastExposed: t }, rash); };
  assert.deepEqual(["2027-01-09 23:59", "2027-01-10", "2027-01-18 23:59", "2027-01-19"].map(at), [true, false, false, true]);
});

test("exported cells cannot run as spreadsheet formulas", () => {
  assert.equal(Roster.toCsv([["=1+1", 'a"b']]), `"'=1+1","a""b"\r\n`);
});

test("a saved list can be opened again", () => {
  const row = { name: "A", phone: "+1 555", born: "1990-01-01", exposed: "2027-01-13", flags: "called" };
  const saved = Roster.toCsv([[...Roster.COLUMNS, ...Roster.PLAN_COLUMNS], Roster.COLUMNS.map((c) => row[c])]);
  const { people, problems } = read(saved);
  assert.deepEqual(problems, []);
  assert.equal(people[0].phone, "+1 555");
  assert.ok(people[0].called);
});
