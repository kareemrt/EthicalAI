// An invented person, used by "Show example". Each month shows a different way to qualify, or not.
const DEMO = {
  state: 'NE',
  kind: 'renew',
  since: '2026-08',
  month: '2027-01',
  needed: 2,
  notice: '2027-01-04',
  exclusions: [],
  seasonal: false,
  months: {
    '2026-08': { work: 31, income: 434 },
    '2026-09': { work: 42, income: 588 },
    '2026-10': { work: 52, income: 560, volunteer: 30 },
    '2026-11': { work: 36, income: 504, school: 'credits', schoolAmount: 3 },
    '2026-12': { work: 45, income: 630 },
    '2027-01': { work: 8, income: 112 },
  },
};
