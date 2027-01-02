const test = require('node:test');
const assert = require('node:assert/strict');
const { addMonths, reviewMonths, monthsBefore, replyBy, makePlan } = require('../src/plan.js');

const renew = { kind: 'renew', since: '2026-08', month: '2027-01', needed: 1 };

test('months cross the new year in both directions', () => {
  assert.equal(addMonths('2026-12', 1), '2027-01');
  assert.equal(addMonths('2027-01', -1), '2026-12');
  assert.equal(addMonths('2027-01', -13), '2025-12');
});

test('applying looks at the months just before', () => {
  assert.deepEqual(reviewMonths({ kind: 'apply', month: '2027-02', needed: 3 }), ['2026-11', '2026-12', '2027-01']);
});

test('CMS example: renewing July to December can use any of the six months', () => {
  const months = reviewMonths({ kind: 'renew', since: '2027-07', month: '2027-12', needed: 1 });
  assert.equal(months.length, 6);
  assert.deepEqual(monthsBefore('2027-07'), ['2027-01', '2027-02', '2027-03', '2027-04', '2027-05', '2027-06']);
});

test('renewing picks the month with the least to prove, not the latest', () => {
  const plan = makePlan({ ...renew, months: { '2026-09': { income: 600 }, '2026-12': { work: 50, volunteer: 30 } } }, '2027-01');
  assert.equal(plan.status, 'met');
  assert.deepEqual(plan.chosen.map((c) => c.month), ['2026-09']);
});

test('applying needs every month', () => {
  const plan = makePlan({ kind: 'apply', month: '2027-02', needed: 2, months: { '2027-01': { work: 90 } } }, '2027-02');
  assert.equal(plan.status, 'short');
  assert.equal(plan.missing, 1);
});

test('an exemption wins over everything else', () => {
  const plan = makePlan({ ...renew, exclusions: ['snap'], months: {} }, '2027-01');
  assert.equal(plan.status, 'excluded');
});

test('a month that relies on a state choice is reported as such', () => {
  assert.equal(makePlan({ ...renew, months: { '2026-10': { event: 'disaster' } } }, '2027-01').status, 'depends');
});

test('gaps list the month that can still be fixed first', () => {
  const plan = makePlan({ ...renew, months: { '2026-10': { work: 79 }, '2027-01': { work: 10 } } }, '2027-01');
  assert.equal(plan.gaps[0].month, '2027-01');
  assert.equal(plan.gaps[1].month, '2026-10');
});

test('seasonal income is read from the six months before each month', () => {
  const months = Object.fromEntries(['2026-06', '2026-07', '2026-08', '2026-09', '2026-10', '2026-11'].map((m) => [m, { income: m < '2026-09' ? 1500 : 0 }]));
  const answers = { kind: 'apply', month: '2027-01', needed: 1, months };
  assert.equal(makePlan(answers, '2027-01').status, 'short');
  assert.equal(makePlan({ ...answers, seasonal: true }, '2027-01').status, 'met');
});

test('the reply date counts 5 days for mail, then 30 days including the first', () => {
  assert.equal(replyBy('2027-01-04'), '2027-02-07');
  assert.equal(replyBy('nonsense'), null);
});
