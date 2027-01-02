// Cases marked "CMS example" use the numbers printed in the Federal Register, 91 FR, June 3, 2026.
const test = require('node:test');
const assert = require('node:assert/strict');
const { checkMonth, EXCLUSIONS, EVENTS } = require('../src/rules.js');

const ids = (...args) => checkMonth(...args).routes.map((r) => r.id);

test('80 hours meets the rule and 79 does not', () => {
  assert.deepEqual(ids({ work: 80 }), ['hours']);
  assert.deepEqual(ids({ work: 79 }), []);
  assert.equal(checkMonth({ work: 79 }).shortHours, 1);
});

test('CMS example: $650 of income is enough, and the line is $580', () => {
  assert.deepEqual(ids({ income: 650 }), ['income']);
  assert.deepEqual(ids({ income: 580 }), ['income']);
  assert.deepEqual(ids({ income: 579.99 }), []);
});

test('CMS example: 4 credits plus 30 hours of work is 81.96 hours', () => {
  const result = checkMonth({ school: 'credits', schoolAmount: 4, work: 30 });
  assert.equal(result.hours, 81.96);
  assert.equal(result.best.id, 'hours');
});

test('CMS example: 6 credits below half-time is 77.94 hours, just short', () => {
  const result = checkMonth({ school: 'credits', schoolAmount: 6 });
  assert.equal(result.hours, 77.94);
  assert.equal(result.best, null);
});

test('half-time school is enough alone, and its hours are not added to others', () => {
  const result = checkMonth({ school: 'half', schoolAmount: 20, work: 60 });
  assert.deepEqual(result.routes.map((r) => r.id), ['school']);
  assert.equal(result.hours, 60);
});

test('CMS example: $380 may become 52 hours, leaving 28 to find', () => {
  assert.deepEqual(ids({ income: 380, volunteer: 27 }), []);
  const { best } = checkMonth({ income: 380, volunteer: 28 });
  assert.equal(best.id, 'estimate');
  assert.equal(best.depends, true);
});

test('income is never turned into hours when the hours are known', () => {
  assert.deepEqual(ids({ income: 380, work: 30, volunteer: 30 }), []);
});

test('CMS example: a seasonal worker averaging $500 falls short', () => {
  assert.deepEqual(ids({}, [0, 0, 0, 0, 1500, 1500]), []);
  assert.deepEqual(ids({}, [0, 0, 0, 1500, 1500, 1500]), ['seasonal']);
});

test('a seasonal average needs all six months', () => {
  assert.deepEqual(ids({}, [9000, 0, 0, 0, 0, '']), []);
});

test('uses the fewest activities that reach 80, then the most hours', () => {
  const few = checkMonth({ work: 50, volunteer: 31, program: 35 }).best;
  assert.equal(few.proofs.length, 2);
  assert.match(few.name, /^85 hours of work \+ job training$/);
});

test('a route that depends on the state never outranks a certain one', () => {
  const { best } = checkMonth({ event: 'hospital', work: 40, volunteer: 40 });
  assert.equal(best.id, 'hours');
});

test('blank, negative and junk answers count as nothing', () => {
  assert.equal(checkMonth({ work: '', volunteer: -90, income: 'abc' }).best, null);
  assert.equal(checkMonth().best, null);
});

test('every exemption and event has proof and a citation', () => {
  for (const item of [...EXCLUSIONS, ...EVENTS]) assert.ok(item.label && item.proof && /^435\.55\d/.test(item.cite), item.id);
});
