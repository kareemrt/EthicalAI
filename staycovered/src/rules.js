// The federal rule, 42 CFR 435.550 to 435.563, as plain data and small functions.
// One month goes in. Every way that month could meet the rule comes out.
// Each entry here has a matching row in docs/rules.md.

const Rules = (() => {
  const HOURS = 80;
  const MIN_WAGE = 7.25; // federal, even where the state minimum wage is higher
  const INCOME = HOURS * MIN_WAGE; // $580
  const HOURS_PER_CREDIT = 3 * 4.33; // 3 hours a week per credit, 4.33 weeks a month

  // People the rule does not apply to. Ordered by how easily a state can confirm each one.
  const EXCLUSIONS = [
    {
      id: 'other-medicaid',
      label: 'I am under 19, 65 or older, on Medicare, or on Medicaid because of a disability or SSI',
      proof: 'ID showing your age, your Medicare card, or your SSI or disability letter',
      cite: '435.551',
    },
    {
      id: 'snap',
      label: 'My household gets SNAP (food stamps), and SNAP work rules apply to me',
      help: 'You count even if SNAP has not checked your hours. If SNAP excused you from its work rules, leave this blank.',
      proof: 'SNAP approval letter, and any SNAP letter saying its work rules apply to you',
      cite: '435.554(c)(7)',
    },
    {
      id: 'tanf',
      label: 'I get TANF (cash help) and meet its work rules',
      proof: 'TANF approval letter',
      cite: '435.554(c)(6)',
    },
    {
      id: 'pregnant',
      label: 'I am pregnant, or still covered after a pregnancy',
      help: 'Most states cover you for 12 months after a pregnancy ends.',
      proof: 'Note from a clinic with the due date or the date the pregnancy ended',
      cite: '435.554(c)(10)',
    },
    {
      id: 'child',
      label: 'I care for a child aged 13 or younger who lives with me or is family',
      help: 'More than one adult in a home can count. A grandparent or aunt who helps regularly can count too.',
      proof: 'Birth certificate, school or benefits record for the child, or a signed note on the care you give',
      cite: '435.554(c)(3)',
    },
    {
      id: 'disabled-relative',
      label: 'I care for a disabled person who lives with me or is family',
      help: 'They do not need to be on disability benefits. Regular help counts.',
      proof: 'Note from their doctor, or a signed note on the care you give',
      cite: '435.554(c)(3)',
    },
    {
      id: 'care-80',
      label: 'I spend 80 or more hours a month caring for a young child or disabled person who is not family and does not live with me',
      help: 'Fewer hours than this still count as work. Add them to each month in step 3.',
      proof: 'Signed note from you or the family, with the hours',
      cite: '435.554(c)(3)(i)(C)',
    },
    {
      id: 'veteran',
      label: 'I am a veteran with a 100% (total) VA disability rating',
      proof: 'VA rating letter',
      cite: '435.554(c)(4)',
    },
    {
      id: 'native',
      label: 'I am American Indian or Alaska Native, or can use the Indian Health Service',
      proof: 'Tribal enrollment card, or a letter from an Indian health clinic',
      cite: '435.554(c)(2)',
    },
    {
      id: 'foster',
      label: 'I am under 26 and was in foster care when I turned 18 or aged out',
      proof: 'Letter from the foster care agency',
      cite: '435.554(c)(1)',
    },
    {
      id: 'rehab',
      label: 'I am in a drug or alcohol treatment program',
      help: 'Your state may ask for a minimum amount of time in the program.',
      proof: 'Letter from the program',
      cite: '435.554(c)(8)',
    },
    {
      id: 'frail',
      label: 'I have a serious health condition',
      help: 'This includes a disability, a disabling mental health condition, a substance use disorder, or a serious or complex illness.',
      proof: 'Note from your doctor naming the condition, and how it limits you if it does',
      cite: '435.554(c)(5)',
      caution:
        'Federal rules also asked for proof that the condition makes it hard to meet the 80 hours. A court struck that part down in October 2026, and the government has appealed. If the condition limits you, have your doctor say so, in case your state still asks.',
    },
  ];

  // Things that can cover a single month. "depends" means each state decides whether to offer it.
  const EVENTS = [
    {
      id: 'excluded-part',
      label: 'Something in step 2 was true for part of it',
      name: 'an exemption that applied for part of the month',
      proof: 'Proof of the exemption, with dates',
      cite: '435.553(a)(4)',
    },
    {
      id: 'jail',
      label: 'In jail or prison then, or in the 3 months before',
      name: 'time in jail or prison',
      proof: 'Release papers',
      cite: '435.553(b)',
    },
    {
      id: 'hospital',
      label: 'Stayed in a hospital or nursing home',
      name: 'a hospital or nursing home stay',
      proof: 'Discharge papers',
      cite: '435.555(d)(1)',
      depends: true,
    },
    {
      id: 'travel',
      label: 'Had to travel far for medical care (me or my dependent)',
      name: 'travel for medical care',
      proof: 'Appointment letter from the clinic',
      cite: '435.555(d)(4)',
      depends: true,
    },
    {
      id: 'disaster',
      label: 'My county had a federally declared disaster',
      name: 'a disaster in your county',
      proof: 'Proof of address',
      cite: '435.555(d)(2)',
      depends: true,
    },
  ];

  const num = (v) => Math.max(0, Number(v) || 0);
  const filled = (v) => v !== undefined && v !== null && v !== '';
  const round = (n) => Math.round(n * 100) / 100;

  function schoolHours({ school, schoolAmount }) {
    if (school === 'credits') return round(num(schoolAmount) * HOURS_PER_CREDIT);
    if (school === 'class') return num(schoolAmount);
    return 0;
  }

  // Hours by activity, each with the paper that proves it.
  function activities(month) {
    return [
      { name: 'work', hours: num(month.work), proof: 'Pay stubs, schedule, or a note from whoever you worked for, showing hours' },
      { name: 'volunteering', hours: num(month.volunteer), proof: 'Letter from the organization with dates, hours and a contact' },
      { name: 'job training', hours: num(month.program), proof: 'Letter from the training program with hours' },
      { name: 'school', hours: schoolHours(month), proof: 'Class schedule or transcript showing credits or class hours' },
    ].filter((a) => a.hours > 0);
  }

  const total = (list) => round(list.reduce((sum, a) => sum + a.hours, 0));

  // The fewest activities that reach 80 hours. Ties go to the most hours, for a safer margin.
  // There are at most four activities, so trying all 15 combinations is instant and exact.
  function fewest(list) {
    let best = null;
    for (let mask = 1; mask < 1 << list.length; mask++) {
      const pick = list.filter((_, i) => mask & (1 << i));
      if (total(pick) < HOURS) continue;
      const better = !best || pick.length < best.length || (pick.length === best.length && total(pick) > total(best));
      if (better) best = pick;
    }
    return best;
  }

  // Average income over the six months before this one, or null if any is unknown.
  function seasonalAverage(before) {
    if (!before || before.length !== 6 || !before.every(filled)) return null;
    return round(before.reduce((sum, v) => sum + num(v), 0) / 6);
  }

  // Every route this month meets, best first: certain before state-dependent, then fewest things to prove.
  function checkMonth(month = {}, incomeBefore = null) {
    const routes = [];
    const income = num(month.income);
    const list = activities(month);
    const event = EVENTS.find((e) => e.id === month.event);

    if (event) {
      routes.push({ id: 'event', name: event.name, proofs: [event.proof], cite: event.cite, depends: Boolean(event.depends) });
    }
    if (month.school === 'half') {
      routes.push({ id: 'school', name: 'school at least half-time', proofs: ['Letter or schedule from your school showing half-time or more'], cite: '435.552(a)(4)' });
    }
    if (income >= INCOME) {
      routes.push({ id: 'income', name: `household income of $${income}`, proofs: ['Pay stubs or other proof of household income'], cite: '435.552(a)(6)' });
    }

    const pick = fewest(list);
    if (pick) {
      routes.push({
        id: 'hours',
        name: `${total(pick)} hours of ${pick.map((a) => a.name).join(' + ')}`,
        proofs: pick.map((a) => a.proof),
        cite: pick.length > 1 ? '435.552(a)(5)' : '435.552(a)',
      });
    }

    const average = seasonalAverage(incomeBefore);
    if (average !== null && average >= INCOME) {
      routes.push({ id: 'seasonal', name: `seasonal work averaging $${average} a month`, proofs: ['Proof that the job is seasonal', 'Proof of income for the 6 months before'], cite: '435.552(a)(7)' });
    }

    // A state may turn low income into hours, but only when nobody knows the hours worked.
    if (!num(month.work) && income > 0 && income < INCOME) {
      const estimated = { name: 'work (estimated from income)', hours: Math.floor(income / MIN_WAGE), proof: 'Proof of income for the month' };
      const withEstimate = fewest([estimated, ...list]);
      if (!pick && withEstimate) {
        routes.push({ id: 'estimate', name: `${total(withEstimate)} hours of ${withEstimate.map((a) => a.name).join(' + ')}`, proofs: withEstimate.map((a) => a.proof), cite: '435.552(e)(2)', depends: true });
      }
    }

    routes.sort((a, b) => Boolean(a.depends) - Boolean(b.depends) || a.proofs.length - b.proofs.length);
    const hours = total(list);
    return {
      routes,
      best: routes[0] || null,
      hours,
      income,
      shortHours: round(Math.max(0, HOURS - hours)),
      shortIncome: round(Math.max(0, INCOME - income)),
    };
  }

  return { HOURS, MIN_WAGE, INCOME, EXCLUSIONS, EVENTS, checkMonth };
})();

if (typeof module === 'object') module.exports = Rules;
