// Who needs what, and by when. Every rule here comes from CDC or state guidance; see docs/rules.md.
// Times are milliseconds on the local wall clock.

const Rules = (() => {
  const HOUR = 3600e3;
  const DAY = 24 * HOUR;

  const MMR_WINDOW = 72 * HOUR;
  const IG_WINDOW = 6 * DAY;
  const DOSE_GAP = 28 * DAY;
  const WATCH = 21 * DAY;
  const WATCH_AFTER_IG = 28 * DAY;

  const TIER = { HIGH_RISK: 1, UNPROTECTED: 2, ONE_DOSE: 3 };

  function monthsOld(born, at) {
    const a = new Date(born), b = new Date(at);
    const months = (b.getUTCFullYear() - a.getUTCFullYear()) * 12 + b.getUTCMonth() - a.getUTCMonth();
    return b.getUTCDate() < a.getUTCDate() ? months - 1 : months;
  }

  // One documented dose is enough for preschoolers and most adults.
  // School-age children and health workers need two.
  function dosesNeeded(person, months) {
    const schoolAge = months >= 5 * 12 && months < 19 * 12;
    return schoolAge || person.healthworker ? 2 : 1;
  }

  // Why this person already counts as immune, or null.
  function immunity(person, months) {
    if (person.immune) return "Lab-confirmed immunity";
    if (person.doses >= dosesNeeded(person, months)) return `${person.doses} documented MMR dose${person.doses > 1 ? "s" : ""}`;
    if (new Date(person.born).getUTCFullYear() < 1957 && !person.healthworker) return "Born before 1957";
    return null;
  }

  // Immunoglobulin into muscle for small children, into a vein for everyone else.
  function immunoglobulin(person, months) {
    const kg = person.weight;
    const intoVein = person.immunocompromised || person.pregnant || (kg ? kg >= 30 : months >= 10 * 12);
    if (intoVein) return `IG by drip (IGIV), 400 mg/kg${kg ? ` = ${Math.round((kg * 400) / 100) / 10} g` : ""}`;
    return `IG injection (IGIM), 0.5 mL/kg${kg ? ` = ${Math.min(Math.round(kg * 5) / 10, 15).toFixed(1)} mL` : ", 15 mL at most"}`;
  }

  // Returns { tier, reason, action, windows, deadline, watchUntil }.
  // tier is null when nobody needs to rush: the person is already protected.
  function assess(person) {
    const months = monthsOld(person.born, person.exposed);
    if (months < 12) person = { ...person, doses: 0 }; // doses before the first birthday do not count
    const mmr = { kind: "MMR", until: person.exposed + MMR_WINDOW };
    const ig = { kind: "IG", until: person.exposed + IG_WINDOW };
    const igAction = immunoglobulin(person, months);

    const plan = (tier, reason, action, windows) => ({
      tier, reason, action, windows,
      deadline: windows.length ? Math.max(...windows.map((w) => w.until)) : null,
      watchUntil: person.lastExposed + (windows.includes(ig) ? WATCH_AFTER_IG : WATCH),
    });

    // Past vaccination does not count for people who are severely immunocompromised.
    if (person.immunocompromised) return plan(TIER.HIGH_RISK, "Severely immunocompromised", igAction, [ig]);

    const immune = immunity(person, months);
    if (immune) return plan(null, immune, "No treatment needed", []);

    if (months < 6) return plan(TIER.HIGH_RISK, "Under 6 months", igAction, [ig]);

    // A single dose does not meet the two-dose rule, but it rules out needing IG.
    if (person.doses > 0) {
      if (person.pregnant || person.noMmr) return plan(null, "1 documented MMR dose, cannot have another now", "No treatment needed", []);
      if (person.lastDose && person.lastDose + DOSE_GAP > mmr.until) return plan(null, "1 MMR dose, too recent for another", "Second dose 28 days after the first", []);
      return plan(TIER.ONE_DOSE, "1 of 2 MMR doses", "Second MMR dose", [mmr]);
    }

    if (person.pregnant) return plan(TIER.HIGH_RISK, "Pregnant, no proof of immunity", igAction, [ig]);
    if (person.noMmr) return plan(TIER.HIGH_RISK, "Cannot have MMR", igAction, [ig]);
    if (months < 12) return plan(TIER.HIGH_RISK, "6 to 11 months", `MMR in the first 72 hours, or ${igAction}`, [mmr, ig]);
    return plan(TIER.UNPROTECTED, "No proof of immunity", "MMR dose", [mmr]);
  }

  return { HOUR, DAY, TIER, assess, monthsOld };
})();

if (typeof module !== "undefined") module.exports = Rules;
