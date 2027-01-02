// Connects the page to the rules. All text is added with textContent, never as HTML.

const $ = (id) => document.getElementById(id);

// Builds an element: h('p', { class: 'note' }, 'text', child, ...)
function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith('on')) el.addEventListener(key.slice(2), value);
    else if (key in el && key !== 'list') el[key] = value;
    else if (value !== false) el.setAttribute(key, value);
  }
  if (props.class) el.className = props.class;
  el.append(...children.flat().filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

const now = new Date();
const thisMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
const monthName = (m) => new Date(`${m}-15T12:00:00`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' });
const dayName = (d) => new Date(`${d}T12:00:00`).toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' });
const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;

const blank = () => ({
  state: '', kind: 'renew', since: Plan.addMonths(thisMonth, -5), month: thisMonth,
  needed: 1, notice: '', exclusions: [], seasonal: false, months: {},
});
let answers = blank();

// ---------- The form ----------

function fillSelect(el, options, value) {
  // Keeps a saved value selectable even when it is outside the usual range.
  if (value && !options.some(([v]) => v === value)) options = [[value, monthName(value)], ...options];
  el.replaceChildren(...options.map(([v, text]) => h('option', { value: v }, text)));
  el.value = value;
}

const monthRange = (from, to) =>
  Array.from({ length: to - from + 1 }, (_, i) => Plan.addMonths(thisMonth, from + i)).map((m) => [m, monthName(m)]);

function drawForm() {
  const applying = answers.kind === 'apply';
  answers.needed = Math.min(answers.needed, applying ? 3 : 6);
  fillSelect($('state'), [['', 'Choose'], ...Object.entries(States.NAMES)], answers.state);
  fillSelect($('since'), monthRange(-13, 6), answers.since);
  fillSelect($('month'), monthRange(-2, 12), answers.month);
  fillSelect($('needed'), Array.from({ length: applying ? 3 : 6 }, (_, i) => [String(i + 1), String(i + 1)]), String(answers.needed));
  $('kind').value = answers.kind;
  $('notice').value = answers.notice;
  $('seasonal').checked = answers.seasonal;
  $('since-field').hidden = applying;
  $('month-label').textContent = applying ? 'Applying in' : 'Renewal due in';

  $('exclusions').replaceChildren(...Rules.EXCLUSIONS.map((e) =>
    h('label', { class: 'check' },
      h('input', {
        type: 'checkbox',
        checked: answers.exclusions.includes(e.id),
        onchange: (event) => {
          answers.exclusions = answers.exclusions.filter((id) => id !== e.id);
          if (event.target.checked) answers.exclusions.push(e.id);
          drawAnswer();
        },
      }),
      h('span', {}, e.label, e.help && h('small', {}, e.help)))));
  drawMonths();
}

function monthInput(month, key, label, unit) {
  const input = h('input', {
    type: 'number', min: 0, step: 'any', inputMode: 'decimal',
    value: answers.months[month]?.[key] ?? '',
    oninput: (e) => setMonth(month, key, e.target.value === '' ? '' : Number(e.target.value)),
  });
  return h('label', {}, label, h('span', { class: 'unit', 'data-unit': unit }, input));
}

function monthSelect(month, key, label, options, redraw) {
  const select = h('select', { onchange: (e) => { setMonth(month, key, e.target.value); if (redraw) redraw(); } },
    options.map(([v, text]) => h('option', { value: v }, text)));
  select.value = answers.months[month]?.[key] ?? '';
  return h('label', {}, label, select);
}

function setMonth(month, key, value) {
  answers.months[month] = { ...answers.months[month], [key]: value };
  drawAnswer();
}

function monthCard(month) {
  const amount = h('div');
  const drawAmount = () => {
    const school = answers.months[month]?.school;
    amount.hidden = !['credits', 'class'].includes(school);
    amount.replaceChildren(...(amount.hidden ? [] : [monthInput(month, 'schoolAmount', school === 'credits' ? 'Credits' : 'Class hours this month', school === 'credits' ? 'cr' : 'hrs')]));
  };
  drawAmount();
  return h('fieldset', { class: 'month' },
    h('legend', {}, monthName(month)),
    h('div', { class: 'grid' },
      monthInput(month, 'income', 'Household income', '$'),
      monthInput(month, 'work', 'Work', 'hrs'),
      monthInput(month, 'volunteer', 'Volunteering', 'hrs'),
      monthInput(month, 'program', 'Job training', 'hrs'),
      monthSelect(month, 'school', 'School', [['', 'None'], ['half', 'Half-time or more'], ['credits', 'Less (credits)'], ['class', 'Less (no credits)']], drawAmount),
      amount,
      monthSelect(month, 'event', 'Anything else?', [['', 'No'], ...Rules.EVENTS.map((e) => [e.id, e.label])])),
    h('div', { id: `meter-${month}` }));
}

function rangeError() {
  return answers.kind === 'renew' && answers.since > answers.month ? 'The renewal month is before the month you were approved. Please check both.' : '';
}

function drawMonths() {
  const error = rangeError();
  $('range-error').hidden = !error;
  $('range-error').textContent = error;
  const review = error ? [] : Plan.reviewMonths(answers);
  const earlier = answers.seasonal && review.length ? Plan.monthsBefore(review[0]) : [];
  $('earlier').replaceChildren(...(earlier.length ? [
    h('fieldset', { class: 'month' },
      h('legend', {}, 'Household income before that'),
      h('p', {}, 'Enter 0 for months with no income.'),
      h('div', { class: 'grid' }, earlier.map((m) => monthInput(m, 'income', monthName(m), '$')))),
  ] : []));
  $('months').replaceChildren(...review.map(monthCard));
  drawAnswer();
}

// ---------- The answer ----------

// Shows whichever is closer: 80 hours or $580.
function meter(c) {
  const byIncome = c.income / Rules.INCOME > c.hours / Rules.HOURS;
  const share = Math.min(1, byIncome ? c.income / Rules.INCOME : c.hours / Rules.HOURS);
  const empty = !c.best && !c.hours && !c.income;
  let text = byIncome ? `$${c.income} of $${Rules.INCOME}` : `${c.hours} of ${Rules.HOURS} hours`;
  if (c.best) text = `${c.best.depends ? 'May count' : 'Counts'}: ${c.best.name}`;
  else if (empty) text = 'Nothing entered yet';
  const level = c.best ? (c.best.depends ? 'maybe' : 'yes') : 'no';
  return h('div', { class: `meter ${level}` },
    h('div', { class: 'bar', 'aria-hidden': 'true' }, h('i', { style: `width:${(c.best ? 1 : share) * 100}%` })),
    h('span', {}, text));
}

function headline(plan) {
  const first = plan.checked[0];
  const n = answers.needed;
  const things = plan.chosen.reduce((sum, c) => sum + c.best.proofs.length, 0);
  const months = plan.chosen.map((c) => monthName(c.month)).join(' and ');
  switch (plan.status) {
    case 'excluded':
      return ['You should not have to count hours', `The rule should not apply to you. Send proof of ${plan.excluded.length > 1 ? 'the easiest one below' : 'this'} and ask for it to be put on your case.`];
    case 'met':
      return ['Your answers meet the rule', `${plan.chosen.length > 2 ? plural(plan.chosen.length, 'month') : months} ${plan.chosen.length > 1 ? 'are' : 'is'} enough, with ${plural(things, 'thing')} to prove.`];
    case 'depends':
      return ['You may meet the rule', 'This relies on something each state can choose to allow. Ask your Medicaid office before you count on it.'];
    default:
      if (!plan.checked.some((c) => c.hours || c.income || c.best)) return ['Fill in what you know', `You need ${plural(n, 'month')} that ${n > 1 ? 'count' : 'counts'}${first ? '' : ', once the dates above are fixed'}. The answer updates as you type.`];
      return [`You need ${plural(plan.missing, 'more month')}`, `${plan.chosen.length} of ${n} so far.`];
  }
}

function gapAdvice(c) {
  const ways = `${plural(c.shortHours, 'more hour')}, or $${c.shortIncome} more household income`;
  return h('li', {}, h('b', {}, monthName(c.month)), ` ${c.open ? 'still needs' : 'was short by'} ${ways}.`, c.open && ' There is still time.');
}

// One thing to prove, with a tick box for having it and one for when no paper exists.
const proofLine = (text, when) => h('li', { class: 'proof' },
  h('b', {}, text), when && ` for ${when}`,
  h('span', { class: 'ticks' }, h('span', {}, '☐ Attached'), h('span', {}, '☐ No paper exists. I explain below.')));

function proofSheet(plan) {
  const excluded = plan.status === 'excluded';
  const e = plan.excluded[0];
  const lines = excluded
    ? [proofLine(e.proof)]
    : plan.chosen.flatMap((c) => c.best.proofs.map((p) => proofLine(p, monthName(c.month))));
  const verb = plan.status === 'depends' ? 'I ask you to consider these months:' : 'I met the requirement in these months:';
  return h('div', { class: 'sheet' },
    h('h2', {}, 'Proof sheet'),
    h('p', {}, 'To: the Medicaid office', answers.state && `, ${States.NAMES[answers.state]}`),
    h('p', { class: 'blanks' }, 'Name', h('i'), 'Case or ID number', h('i')),
    excluded
      ? h('p', {}, 'The community engagement requirement does not apply to me, for this reason: ', h('b', {}, e.label), ` (42 CFR ${e.cite}). Please record this on my case.`)
      : h('div', {}, h('p', {}, verb), h('ul', {}, plan.chosen.map((c) => h('li', {}, h('b', {}, monthName(c.month)), `: ${c.best.name} (42 CFR ${c.best.cite})`)))),
    h('p', {}, 'Proof:'),
    h('ul', { class: 'proofs' }, lines),
    h('p', {}, 'Please check the records you already hold before asking me for more (42 CFR 435.557(b)). If you cannot confirm this, please tell me in writing what is missing and how to appeal.'),
    h('p', { class: 'blanks' }, 'Explanation', h('i')),
    h('p', { class: 'blanks' }, h('i')),
    h('p', {}, 'This is true to the best of my knowledge.'),
    h('p', { class: 'blanks' }, 'Signature', h('i'), 'Date', h('i')));
}

function drawAnswer() {
  const state = States.status(answers.state);
  $('state-note').hidden = !state;
  $('state-note').className = `note ${state?.kind === 'enforcing' ? 'warn' : ''}`;
  $('state-note').textContent = state?.text ?? '';

  const plan = rangeError()
    ? { status: 'short', excluded: [], checked: [], chosen: [], gaps: [], missing: answers.needed, replyBy: null }
    : Plan.makePlan(answers, thisMonth);
  for (const c of plan.checked) $(`meter-${c.month}`).replaceChildren(meter(c));

  if (state?.kind === 'none') {
    $('answer').replaceChildren(h('div', { class: 'verdict excluded' }, h('h2', {}, 'You do not need this'), h('p', {}, state.text)));
    return;
  }

  const [title, detail] = headline(plan);
  const ready = plan.status !== 'short';
  const started = plan.checked.some((c) => c.hours || c.income);
  const gaps = plan.gaps.filter((c) => c.hours || c.income || c.open).slice(0, 3);

  $('answer').replaceChildren(...[
    h('div', { class: `verdict ${plan.status}` }, h('h2', {}, title), h('p', {}, detail)),
    plan.replyBy && h('p', { class: 'deadline' }, 'Reply by ', h('b', {}, dayName(plan.replyBy)), '. If your letter gives an earlier date, use that one. Send what you have even if it is not complete.'),
    plan.status === 'excluded' && h('ul', { class: 'picks' }, plan.excluded.map((e) => h('li', {}, h('b', {}, e.label), h('span', {}, e.proof), e.caution && h('small', {}, e.caution)))),
    plan.status !== 'excluded' && plan.chosen.length > 0 && h('ul', { class: 'picks' }, plan.chosen.map((c) => h('li', {}, h('b', {}, `${monthName(c.month)}: ${c.best.name}`), c.best.proofs.map((p) => h('span', {}, p))))),
    !ready && started && h('div', {},
      gaps.length > 0 && h('ul', {}, gaps.map(gapAdvice)),
      h('p', {}, 'Check for anything you left out: unpaid work, a second job, income from others in your household, or a tick in step 2. ',
        answers.kind === 'apply' ? 'If you are refused, you can apply again at any time.' : 'If you lose coverage, you can apply again at any time.')),
    ready && h('button', { class: 'primary', type: 'button', onclick: () => print() }, 'Print proof sheet'),
    ready && proofSheet(plan),
  ].filter(Boolean));
}

// ---------- Saving and opening ----------

// Keeps only the fields we know, so a damaged or edited file cannot break the page.
function clean(data) {
  const isMonth = (v) => /^\d{4}-(0[1-9]|1[0-2])$/.test(v);
  const base = blank();
  const months = {};
  for (const [m, v] of Object.entries(data.months ?? {})) {
    if (!isMonth(m) || !v) continue;
    months[m] = {};
    for (const key of ['income', 'work', 'volunteer', 'program', 'schoolAmount']) if (Number.isFinite(v[key])) months[m][key] = v[key];
    if (['half', 'credits', 'class'].includes(v.school)) months[m].school = v.school;
    if (Rules.EVENTS.some((e) => e.id === v.event)) months[m].event = v.event;
  }
  return {
    state: States.NAMES[data.state] ? data.state : '',
    kind: data.kind === 'apply' ? 'apply' : 'renew',
    since: isMonth(data.since) ? data.since : base.since,
    month: isMonth(data.month) ? data.month : base.month,
    needed: Math.min(6, Math.max(1, Math.round(data.needed) || 1)),
    notice: /^\d{4}-\d\d-\d\d$/.test(data.notice) ? data.notice : '',
    exclusions: Rules.EXCLUSIONS.map((e) => e.id).filter((id) => data.exclusions?.includes?.(id)),
    seasonal: data.seasonal === true,
    months,
  };
}

function load(data) {
  answers = clean(data);
  drawForm();
}

$('example').onclick = () => load(DEMO);
$('clear').onclick = () => { if (confirm('Clear everything you entered?')) load({}); };
$('open').onclick = () => $('file').click();
$('file').onchange = async (e) => {
  try { load(JSON.parse(await e.target.files[0].text()) ?? {}); } catch { alert('That file could not be read. Choose a file saved from this page.'); }
  e.target.value = '';
};
$('save').onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(answers, null, 2)], { type: 'application/json' }));
  h('a', { href: url, download: 'stay-covered.json' }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};

$('state').onchange = (e) => { answers.state = e.target.value; drawAnswer(); };
$('notice').oninput = (e) => { answers.notice = e.target.value; drawAnswer(); };
$('seasonal').onchange = (e) => { answers.seasonal = e.target.checked; drawMonths(); };
for (const id of ['since', 'month']) $(id).onchange = (e) => { answers[id] = e.target.value; drawMonths(); };
$('needed').onchange = (e) => { answers.needed = Number(e.target.value); drawMonths(); };
$('kind').onchange = (e) => { answers.kind = e.target.value; drawForm(); };
$('form').onsubmit = (e) => e.preventDefault();
$('as-of').textContent = States.AS_OF;

drawForm();
