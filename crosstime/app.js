// Connects the page to core.js: reads the form, runs the stopwatch, draws the report.

const $ = (id) => document.getElementById(id);
const FIELDS = ['name', 'width', 'setback', 'walk', 'flash', 'buffer', 'pace'];
const EXAMPLE = { name: 'Main St at 5th Ave', width: 80, setback: 6, walk: 7, flash: 20, buffer: 4 };
const RESULT = { ok: '✓ Enough', short: '✕ Too short', close: '≈ Too close to call', unknown: '? Time the steady hand' };

const metric = () => $('units').value === 'm';
const seconds = (x) => (x === null ? 'not timed' : `${x.toFixed(1)} s`);

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

// ---- Form ----

function readForm() {
  const number = (id) => ($(id).value.trim() === '' ? NaN : Number($(id).value));
  const feet = (id) => number(id) * (metric() ? FEET_PER_METRE : 1);
  return {
    name: $('name').value.trim(),
    width: feet('width'),
    setback: feet('setback'),
    walk: number('walk'),
    flash: number('flash'),
    // validity catches "1.2.3", which reads as an empty value
    buffer: $('buffer').value === '' && !$('buffer').validity.badInput ? null : number('buffer'),
  };
}

function people() {
  const time = Number($('pace').value);
  if (!(time > 0)) return PEOPLE;
  const distance = metric() ? 6 * FEET_PER_METRE : 20;
  return [...PEOPLE, { id: 'you', name: 'You', speed: distance / time }];
}

function fill(values) {
  for (const id of FIELDS) $(id).value = values[id] ?? '';
}

// The address bar holds the form, so a reload or a bookmark keeps it.
function save() {
  const values = FIELDS.filter((id) => $(id).value !== '').map((id) => [id, $(id).value]);
  history.replaceState(null, '', `#${new URLSearchParams([['units', $('units').value], ...values])}`);
}

function load() {
  const saved = Object.fromEntries(new URLSearchParams(location.hash.slice(1)));
  if (saved.units === 'm') $('units').value = 'm';
  fill(saved.units ? saved : EXAMPLE);
  $('example').hidden = Boolean(saved.units);
}

function edited() {
  $('example').hidden = true;
  save();
  draw();
}

function changeUnits() {
  const factor = metric() ? 1 / FEET_PER_METRE : FEET_PER_METRE;
  for (const id of ['width', 'setback']) {
    if ($(id).value !== '') $(id).value = Math.round($(id).value * factor * 100) / 100;
  }
  if ($('pace').value !== '') $('pace').value = Math.round($('pace').value * (metric() ? 6 * FEET_PER_METRE / 20 : 20 / (6 * FEET_PER_METRE)) * 100) / 100;
  save();
  draw();
}

// ---- Stopwatch ----

const STEPS = [
  { field: 'walk', button: 'Tap when the hand starts flashing' },
  { field: 'flash', button: 'Tap when the hand stops flashing' },
  { field: 'buffer', button: 'Tap when cross traffic gets green' },
];
let step = -1;
let since = 0;

function tap() {
  const now = performance.now();
  if (step === -1) {
    if (!$('example').hidden) fill({ setback: metric() ? 1.8 : 6 }); // never mix the example with real timings
    for (const { field } of STEPS) $(field).value = '';
  } else {
    $(STEPS[step].field).value = ((now - since) / 1000).toFixed(1);
  }
  since = now;
  step = step === STEPS.length - 1 ? -1 : step + 1;
  $('tap').textContent = step === -1 ? 'Time it again' : STEPS[step].button;
  $('tap').classList.toggle('running', step !== -1);
  $('hint').textContent = step === -1
    ? 'Done. Time it again to be sure, and at a busy hour too. Some signals change during the day.'
    : 'Timing. If you miss a tap, choose Clear everything and start again.';
  edited();
}

function clearAll() {
  step = -1;
  fill({ setback: metric() ? 1.8 : 6 });
  $('tap').textContent = 'Start: tap when WALK appears';
  $('tap').classList.remove('running');
  $('hint').textContent = "You'll tap four times. Or type the seconds below.";
  edited();
}

// ---- Report ----

function draw() {
  for (const node of document.querySelectorAll('[data-unit]')) node.textContent = metric() ? 'm' : 'ft';
  document.querySelector('[data-pace]').textContent = metric() ? '6 m' : '20 ft';

  const c = readForm();
  const errors = step === -1 ? problems(c) : [];
  $('errors').replaceChildren(...errors.map((text) => el('p', { textContent: text })));
  $('report').hidden = step !== -1 || errors.length > 0;
  if ($('report').hidden) return;

  drawHeadline(c);
  drawChart(c);
  drawChecks(c);
  drawAsk(c);
}

function drawHeadline(c) {
  const group = people().filter((p) => p.id !== 'you');
  const caught = group.filter((p) => cross(c, p.speed).early.status === 'short');
  const slowest = group.at(-1);
  const { left } = cross(c, slowest.speed).early;
  $('headline').textContent = caught.length
    ? `A typical ${slowest.name.toLowerCase()} is still ${toGo(left, metric())} from the curb when cross traffic gets green.`
    : 'Everyone listed gets across, or very nearly, if they start as WALK appears.';

  const pace = slowestPace(c);
  const speed = metric() ? `${(pace / FEET_PER_METRE).toFixed(2)} m/s` : `${pace.toFixed(1)} ft/s`;
  const status = check(c).map((r) => r.status);
  const guidance = status.includes('short') ? 'It looks shorter than the US guidance.'
    : status.includes('unknown') ? 'Time the steady hand to compare it fully with the US guidance.'
      : status.includes('close') ? 'It is too close to the US guidance to call by hand.'
        : 'It meets the US guidance.';
  $('summary').textContent = `This signal needs a pace of at least ${speed}, with no delay in starting. ${guidance}`
    + (c.buffer === null ? ' The steady hand was not timed, so this assumes the 2 second minimum.' : '');
}

function drawChart(c) {
  const when = document.querySelector('[name=when]:checked').value;
  const trips = people().map((p) => ({ ...p, ...cross(c, p.speed)[when] }));
  const go = c.walk + clearance(c);
  const end = Math.max(go * 1.15, ...trips.map((t) => t.start + t.need)) * 1.02;
  const at = (from, to, node) => {
    node.style.left = `${(from / end) * 100}%`;
    node.style.width = `${((to - from) / end) * 100}%`;
    return node;
  };

  const phases = [['walk', 'Walk', 0, c.walk], ['flash', 'Flashing', c.walk, c.walk + c.flash],
    ['steady', 'Steady', c.walk + c.flash, go], ['go', 'Cross traffic', go, end]];
  const signal = el('div', { className: 'track signal' }, ...phases.map(([kind, name, from, to]) =>
    at(from, to, el('span', { className: kind, textContent: (to - from) / end > 0.13 ? name : '', title: `${name}: from ${from.toFixed(1)} s` }))));

  const rows = trips.map((t) => {
    const stop = t.start + t.need;
    const track = el('div', { className: 'track' }, at(t.start, Math.min(stop, go), el('span', { className: 'bar' })));
    if (stop > go) track.append(at(go, stop, el('span', { className: 'bar late' })));
    track.append(at(go, go, el('i')));
    const outcome = t.status === 'ok' ? '✓ across' : t.status === 'close' ? '≈ just about' : `✕ ${toGo(t.left, metric())} to go`;
    const title = `${t.name}: ${t.need.toFixed(1)} s to cross, ${(go - t.start).toFixed(1)} s available`;
    return el('div', { className: 'row', title }, el('div', {}, el('b', { textContent: t.name }), el('span', { className: t.status, textContent: outcome })), track);
  });

  const axis = el('div', { className: 'track axis' });
  const gap = [5, 10, 20, 30, 60, 120, 300].find((n) => end / n <= 7) ?? 600;
  for (let s = 0; s < end * 0.97; s += gap) axis.append(at(s, s, el('span', { textContent: s ? `${s} s` : '0' })));

  $('chart').replaceChildren(
    el('div', { className: 'row' }, el('div', { textContent: 'Signal' }), signal),
    ...rows,
    el('div', { className: 'row' }, el('div'), axis),
  );
}

function drawChecks(c) {
  $('checks').replaceChildren(...check(c).map((r) => el('tr', {},
    el('th', { scope: 'row', textContent: r.name }),
    el('td', { textContent: seconds(r.need) }),
    el('td', { textContent: r.status === 'unknown' && r.have !== null ? 'not fully timed' : seconds(r.have) }),
    el('td', { className: r.status, textContent: RESULT[r.status] }))));
}

function drawAsk(c) {
  const chosen = $('target').value || 'cane';
  const group = people();
  $('target').replaceChildren(...group.map((p) => el('option', { value: p.id, textContent: p.name })));
  const person = group.find((p) => p.id === chosen) ?? group.find((p) => p.id === 'cane');
  $('target').value = person.id;

  const want = timing(c, person.speed);
  const text = letter(c, person, metric());
  $('ask').textContent = text
    ? `Ask for about ${want.walk} s of WALK, then ${want.clear} s before cross traffic gets green. It now has ${seconds(c.walk)} and ${c.buffer === null ? 'an unknown time' : seconds(clearance(c))}.`
    : 'This signal already gives enough time for this pace. No letter needed.';
  $('letter').textContent = text ?? '';
  $('letter').hidden = !text;
  $('copy').hidden = !text;
}

async function copyLetter() {
  try {
    await navigator.clipboard.writeText($('letter').textContent);
    $('copy').textContent = 'Copied';
  } catch {
    getSelection().selectAllChildren($('letter'));
    $('copy').textContent = 'Selected. Copy it from here';
  }
  setTimeout(() => { $('copy').textContent = 'Copy letter'; }, 2500);
}

$('form').addEventListener('submit', (e) => e.preventDefault());
for (const id of FIELDS) $(id).addEventListener('input', edited);
$('units').addEventListener('change', changeUnits);
$('when').addEventListener('change', draw);
$('target').addEventListener('change', draw);
$('tap').addEventListener('click', tap);
$('clear').addEventListener('click', clearAll);
$('copy').addEventListener('click', copyLetter);
$('print').addEventListener('click', () => print());

load();
draw();
