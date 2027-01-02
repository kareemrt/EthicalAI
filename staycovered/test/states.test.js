const test = require('node:test');
const assert = require('node:assert/strict');
const { NAMES, status } = require('../src/states.js');

test('all 50 states and DC are covered, in the published numbers', () => {
  const kinds = Object.keys(NAMES).map((code) => status(code).kind);
  const count = (kind) => kinds.filter((k) => k === kind).length;
  assert.equal(kinds.length, 51);
  assert.equal(count('none'), 7);
  assert.equal(count('enforcing'), 12);
  assert.equal(count('waiting'), 32); // 30 states and DC chose to wait, and Alaska has its own delay
});

test('an unknown state gives no answer', () => assert.equal(status('ZZ'), null));
