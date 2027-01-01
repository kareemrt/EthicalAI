const test = require("node:test");
const assert = require("node:assert/strict");
const { assess, HOUR, DAY, TIER } = require("../src/rules.js");

const exposed = Date.UTC(2027, 0, 13, 9);
const contact = (born, extra = {}) =>
  assess({ born: Date.parse(born), exposed, lastExposed: exposed, doses: 0, weight: null, lastDose: null, ...extra });
const hours = (plan) => (plan.deadline - exposed) / HOUR;

// One row per row of the CDC and Michigan tables: [who, born, extra, tier, hours to act, treatment].
const TABLE = [
  ["under 6 months", "2026-09-01", {}, TIER.HIGH_RISK, 144, /IGIM/],
  ["6 to 11 months", "2026-04-01", {}, TIER.HIGH_RISK, 144, /MMR.*IGIM/],
  ["infant whose early dose does not count", "2026-04-01", { doses: 1 }, TIER.HIGH_RISK, 144, /MMR/],
  ["unvaccinated toddler", "2025-01-01", {}, TIER.UNPROTECTED, 72, /MMR/],
  ["unvaccinated adult", "1990-01-01", {}, TIER.UNPROTECTED, 72, /MMR/],
  ["pregnant, no proof", "1995-01-01", { pregnant: true }, TIER.HIGH_RISK, 144, /IGIV/],
  ["severely immunocompromised, vaccinated", "1990-01-01", { immunocompromised: true, doses: 2 }, TIER.HIGH_RISK, 144, /IGIV/],
  ["severely immunocompromised, born 1950", "1950-01-01", { immunocompromised: true }, TIER.HIGH_RISK, 144, /IGIV/],
  ["small child who cannot have MMR", "2024-01-01", { noMmr: true, weight: 13 }, TIER.HIGH_RISK, 144, /IGIM/],
  ["adult who cannot have MMR", "1990-01-01", { noMmr: true }, TIER.HIGH_RISK, 144, /IGIV/],
  ["school child with one dose", "2018-01-01", { doses: 1 }, TIER.ONE_DOSE, 72, /Second/],
  ["health worker born 1950", "1950-01-01", { healthworker: true }, TIER.UNPROTECTED, 72, /MMR/],
  ["health worker with one dose", "1985-01-01", { healthworker: true, doses: 1 }, TIER.ONE_DOSE, 72, /Second/],
];
for (const [who, born, extra, tier, window, treatment] of TABLE) {
  test(`needs treatment: ${who}`, () => {
    const plan = contact(born, extra);
    assert.equal(plan.tier, tier);
    assert.equal(hours(plan), window);
    assert.match(plan.action, treatment);
  });
}

const PROTECTED = [
  ["born before 1957", "1956-12-31", {}],
  ["preschooler with one dose", "2023-06-01", { doses: 1 }],
  ["school child with two doses", "2018-01-01", { doses: 2 }],
  ["adult with one dose", "1985-01-01", { doses: 1 }],
  ["lab-confirmed immunity, pregnant", "1995-01-01", { immune: true, pregnant: true }],
  ["school child dosed last week", "2018-01-01", { doses: 1, lastDose: Date.UTC(2027, 0, 6) }],
];
for (const [who, born, extra] of PROTECTED) {
  test(`no rush: ${who}`, () => assert.equal(contact(born, extra).tier, null));
}

test("1957 is the cut-off, not before it", () => assert.equal(contact("1957-01-01").tier, TIER.UNPROTECTED));

test("age is counted to the day", () => {
  assert.equal(contact("2026-07-14").reason, "Under 6 months");
  assert.equal(contact("2026-07-13").reason, "6 to 11 months");
  assert.equal(contact("2026-01-13").tier, TIER.UNPROTECTED);
});

test("IG doses follow weight, with the 15 mL limit and the move to a drip at 30 kg", () => {
  const dose = (weight) => contact("2018-01-01", { noMmr: true, weight }).action;
  assert.match(dose(6.4), /3\.2 mL/);
  assert.match(dose(8.1), /4\.1 mL/);
  assert.match(dose(30), /IGIV.* 12 g/);
});

test("IG extends the watch for symptoms from 21 to 28 days, counted from the last exposure", () => {
  const lastExposed = exposed + 2 * DAY;
  assert.equal(contact("1990-01-01", { lastExposed }).watchUntil, lastExposed + 21 * DAY);
  assert.equal(contact("2026-09-01", { lastExposed }).watchUntil, lastExposed + 28 * DAY);
});
