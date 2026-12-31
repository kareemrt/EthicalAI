const test = require('node:test');
const assert = require('node:assert/strict');
const { PEOPLE, FEET_PER_METRE, problems, check, cross, slowestPace, timing, letter } = require('./core.js');

const base = { name: 'Main St', width: 80, setback: 6, walk: 7, flash: 20, buffer: 4 };
const statuses = (change) => check({ ...base, ...change }).map((r) => r.status);
const person = (id) => PEOPLE.find((p) => p.id === id);

test('a crossing can meet the guidance and still strand a walker user', () => {
  assert.deepEqual(statuses(), ['ok', 'ok', 'ok', 'ok']);
  const { early } = cross(base, person('walker').speed);
  assert.equal(early.status, 'short');
  assert.ok(Math.abs(early.left - (86 - 2.07 * 31)) < 1e-9);
});

test('the guidance uses 3.5 ft/s for clearance and 3 ft/s for the whole trip', () => {
  const [clear, total] = check({ ...base, width: 105, setback: 6 });
  assert.equal(clear.need, 30);
  assert.equal(total.need, 37);
  assert.equal(clear.status, 'short');
});

test('results inside stopwatch error are not called', () => {
  assert.equal(statuses({ width: 84 })[0], 'close'); // needs exactly 24, has 24
  assert.equal(statuses({ width: 84, flash: 18.9 })[0], 'short');
  assert.equal(statuses({ width: 84, flash: 21.1 })[0], 'ok');
});

test('an untimed steady hand is never reported as a failure', () => {
  assert.deepEqual(statuses({ width: 200, buffer: null }), ['unknown', 'unknown', 'ok', 'unknown']);
  assert.equal(statuses({ width: 40, buffer: null })[0], 'ok'); // long enough whatever the buffer
});

test('exactly the minimum WALK and steady hand pass', () => {
  assert.deepEqual(statuses({ walk: 7, buffer: 2 }).slice(2), ['ok', 'ok']);
  assert.deepEqual(statuses({ walk: 5, buffer: 0 }).slice(2), ['short', 'short']);
});

test('leaving late never helps when WALK covers the setback', () => {
  for (const p of PEOPLE) {
    const { early, late } = cross(base, p.speed);
    assert.ok(late.left >= early.left);
  }
});

test('the slowest pace gets there exactly on time', () => {
  assert.ok(cross(base, slowestPace(base)).early.left < 1e-9);
});

test('the timing we ask for works for that person, early or late', () => {
  for (const width of [20, 36, 61, 80, 105, 150]) {
    for (const p of [...PEOPLE, { speed: 1.2 }]) {
      const want = timing({ ...base, width }, p.speed);
      const fixed = { ...base, width, walk: want.walk, flash: want.clear - 4 };
      const { early, late } = cross(fixed, p.speed);
      assert.equal(early.left, 0);
      assert.equal(late.left, 0);
      assert.ok(check(fixed).every((r) => r.status === 'ok' || r.status === 'close'));
      assert.ok(timing(fixed, p.speed).enough);
    }
  }
});

test('the timing we ask for never cuts WALK', () => {
  assert.equal(timing({ ...base, walk: 30 }, 2.07).walk, 30);
});

test('no letter when the signal is already long enough', () => {
  assert.equal(letter({ ...base, walk: 20, flash: 60 }, person('walker')), null);
});

test('the letter claims a shortfall only when there is a clear one', () => {
  assert.doesNotMatch(letter(base, person('cane')), /shorter than/);
  assert.match(letter({ ...base, flash: 10 }, person('cane')), /shorter than[\s\S]*paragraph 7/);
  const untimed = letter({ ...base, flash: 10, buffer: null }, person('cane'));
  assert.doesNotMatch(untimed, /shorter than|from the far curb/);
  assert.match(untimed, /not timed/);
});

test('the letter cites the slower-speed paragraph only for slower people', () => {
  const quick = { ...base, flash: 10 };
  assert.match(letter(quick, person('cane')), /Paragraph 10/);
  assert.doesNotMatch(letter(quick, person('adult')), /Paragraph 10/);
});

test('the letter can use metres', () => {
  assert.match(letter({ ...base, width: 24 * FEET_PER_METRE }, person('cane'), true), /Road width: 24 m\n/);
});

test('bad input is named, and a blank steady hand is allowed', () => {
  assert.deepEqual(problems(base), []);
  assert.deepEqual(problems({ ...base, buffer: null }), []);
  for (const field of ['width', 'setback', 'walk', 'flash', 'buffer']) {
    assert.equal(problems({ ...base, [field]: NaN }).length, 1);
    assert.equal(problems({ ...base, [field]: -1 }).length, 1);
  }
});
