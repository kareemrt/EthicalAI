const test = require("node:test");
const assert = require("node:assert/strict");
const Queue = require("../src/queue.js");

const HOUR = 3600e3, DAY = 24 * HOUR;
const FRIDAY = Date.UTC(2027, 0, 15);
const options = (extra = {}) => ({
  now: FRIDAY + 13 * HOUR, callMinutes: 30, leadHours: 1, callers: 1, ...extra,
  hours: { open: 9 * HOUR, close: 17 * HOUR, closedDays: new Set([0, 6]), closedDates: new Set(), ...extra.hours },
});
const person = (household, tier, deadline) => ({ household, tier, deadline });
const outcomes = (people, opts) => Queue.schedule(people, opts).map((r) => r.outcome);

test("a window that shuts over the weekend must be used on Friday", () => {
  const sunday = FRIDAY + 2 * DAY + 10 * HOUR;
  const [result] = Queue.schedule([person("a", 2, sunday)], options());
  assert.equal(result.outcome, "in time");

  const lateFriday = options({ now: FRIDAY + 16.5 * HOUR });
  assert.deepEqual(outcomes([person("a", 2, sunday)], lateFriday), ["unreachable"]);
  const saturday = { hours: { openDates: new Set([FRIDAY + DAY]) } };
  assert.deepEqual(outcomes([person("a", 2, sunday)], options({ now: FRIDAY + 16.5 * HOUR, ...saturday })), ["in time"]);
});

test("holidays count as closed, and expired windows are named as such", () => {
  const monday = FRIDAY + 3 * DAY;
  const opts = options({ now: FRIDAY + 16.5 * HOUR, hours: { closedDates: new Set([monday]) } });
  assert.deepEqual(outcomes([person("a", 1, monday + 12 * HOUR), person("b", 1, FRIDAY)], opts), ["unreachable", "expired"]);
});

test("when there is not time for everyone, the highest risk is kept", () => {
  const soon = FRIDAY + 15 * HOUR; // two calls fit before this
  const people = [person("a", 3, soon), person("b", 2, soon), person("c", 1, soon)];
  assert.deepEqual(outcomes(people, options()), ["missed", "in time", "in time"]);
});

test("someone with days to spare waits for someone with hours", () => {
  const [baby, adult] = Queue.schedule([person("a", 1, FRIDAY + 5 * DAY), person("b", 2, FRIDAY + 15 * HOUR)], options());
  assert.ok(adult.call < baby.call);
  assert.equal(baby.outcome, "in time");
});

test("one call covers a household", () => {
  const people = [person("a", 1, FRIDAY + 5 * DAY), person("a", 2, FRIDAY + 14.5 * HOUR)];
  const results = Queue.schedule(people, options());
  assert.equal(results[0].call, results[1].call);
  assert.deepEqual(results.map((r) => r.outcome), ["in time", "in time"]);
});

test("everyone gets a call, even when it is too late for treatment", () => {
  const people = Array.from({ length: 400 }, (_, i) => person(`h${i}`, 2, FRIDAY + 15 * HOUR));
  assert.ok(Queue.schedule(people, options()).every((r) => r.call !== null));
});

test("callersNeeded is the smallest number that misses nobody", () => {
  const people = Array.from({ length: 7 }, (_, i) => person(`h${i}`, 2, FRIDAY + 15 * HOUR));
  const needed = Queue.callersNeeded(people, options());
  assert.equal(needed, 4);
  assert.ok(outcomes(people, options({ callers: needed - 1 })).includes("missed"));
});

// Small seeded generator, so failures repeat.
function random(seed) {
  return () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };
}

function permutations(items) {
  if (items.length < 2) return [items];
  return items.flatMap((x, i) => permutations(items.toSpliced(i, 1)).map((rest) => [x, ...rest]));
}

test("no other calling order does better, checked against every order of 300 random lists", () => {
  const next = random(7);
  for (let round = 0; round < 300; round++) {
    const people = Array.from({ length: 6 }, (_, i) =>
      person(`h${i}`, 1 + Math.floor(next() * 3), FRIDAY + (14 + next() * 3.5) * HOUR));
    const opts = options({ callers: 1 + Math.floor(next() * 2) });
    // People in time per tier, as a number: one more at high risk outweighs everyone below.
    const score = (list, results) => results.reduce((sum, r, i) => sum + (r.outcome === "in time" ? 10 ** (3 - list[i].tier) : 0), 0);
    const best = Math.max(...permutations(people).map((order) => score(order, Queue.listOrder(order, opts))));
    assert.equal(score(people, Queue.schedule(people, opts)), best, `round ${round}`);
  }
});
