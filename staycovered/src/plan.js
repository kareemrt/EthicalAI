// Turns a person's answers into a plan: which months to prove, how, and by when.

const Plan = (() => {
  const { checkMonth, EXCLUSIONS } = typeof require === 'function' ? require('./rules.js') : Rules;
  const MAX_MONTHS = 12;

  // Months are "YYYY-MM" strings, so they sort and compare as text.
  function addMonths(month, n) {
    const [y, m] = month.split('-').map(Number);
    const count = y * 12 + (m - 1) + n;
    return `${Math.floor(count / 12)}-${String((count % 12) + 1).padStart(2, '0')}`;
  }

  // The months the state may look at.
  // Applying: the 1 to 3 months just before you apply. Renewing: any month since your last approval.
  function reviewMonths({ kind, month, since, needed }) {
    if (kind === 'apply') {
      return Array.from({ length: needed }, (_, i) => addMonths(month, i - needed));
    }
    const list = [];
    for (let m = since; m <= month && list.length < MAX_MONTHS; m = addMonths(m, 1)) list.push(m);
    return list;
  }

  const monthsBefore = (month) => Array.from({ length: 6 }, (_, i) => addMonths(month, i - 6));

  // A notice counts as received 5 days after its date. The 30 days start on that day, so it is day 1.
  function replyBy(noticeDate) {
    const date = new Date(`${noticeDate}T00:00:00Z`);
    if (Number.isNaN(date.getTime())) return null;
    date.setUTCDate(date.getUTCDate() + 5 + 29);
    return date.toISOString().slice(0, 10);
  }

  function makePlan(answers, thisMonth) {
    const { months = {}, seasonal, needed } = answers;
    const incomeBefore = (m) => (seasonal ? monthsBefore(m).map((x) => months[x]?.income) : null);

    const checked = reviewMonths(answers).map((m) => ({
      month: m,
      open: m >= thisMonth, // not over yet, so there is still time to add to it
      ...checkMonth(months[m], incomeBefore(m)),
    }));

    // Certain months first, then the fewest things to prove, then the most recent.
    const chosen = checked
      .filter((c) => c.best)
      .sort((a, b) =>
        Boolean(a.best.depends) - Boolean(b.best.depends) ||
        a.best.proofs.length - b.best.proofs.length ||
        b.month.localeCompare(a.month))
      .slice(0, needed)
      .sort((a, b) => a.month.localeCompare(b.month));

    const excluded = EXCLUSIONS.filter((e) => answers.exclusions?.includes(e.id));
    const certain = chosen.filter((c) => !c.best.depends).length;

    let status = 'short';
    if (excluded.length) status = 'excluded';
    else if (certain >= needed) status = 'met';
    else if (chosen.length >= needed) status = 'depends';

    return {
      status,
      excluded,
      checked,
      chosen,
      missing: Math.max(0, needed - chosen.length),
      // Unmet months, easiest to fix first: still open, then closest to 80 hours.
      gaps: checked.filter((c) => !c.best).sort((a, b) => b.open - a.open || a.shortHours - b.shortHours),
      replyBy: answers.notice ? replyBy(answers.notice) : null,
    };
  }

  return { addMonths, reviewMonths, monthsBefore, replyBy, makePlan };
})();

if (typeof module === 'object') module.exports = Plan;
