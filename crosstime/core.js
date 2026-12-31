// All the logic. Never touches the page. Distances are feet, times are seconds.
//
// A crossing is { name, width, setback, walk, flash, buffer }:
//   width    curb to curb, along the crosswalk
//   setback  from where people wait to the curb
//   walk     how long WALK shows
//   flash    how long the hand flashes
//   buffer   steady hand until cross traffic gets green, or null if not timed

const PEOPLE = [ // Mean walking speeds, ft/s. FHWA-HRT-05-100, Lesson 8.
  { id: 'adult', name: 'Average adult', speed: 4.0 },
  { id: 'wheelchair', name: 'Wheelchair user', speed: 3.55 },
  { id: 'older', name: 'Older adult', speed: 2.8 },
  { id: 'cane', name: 'Cane or crutch user', speed: 2.62 },
  { id: 'walker', name: 'Person using a walker', speed: 2.07 },
];

const RULE = { // MUTCD 11th edition, Section 4I.06
  clearSpeed: 3.5, // paragraph 7
  totalSpeed: 3, // paragraph 14
  minWalk: 7, // paragraph 11
  minBuffer: 2, // paragraph 4
};

const FEET_PER_METRE = 3.28084;
const HAND_ERROR = 1; // Seconds. A stopwatch in the hand can't settle less than this.

// Returns a list of problems, empty if the crossing can be judged.
function problems(c) {
  const bad = (v, low, high) => !Number.isFinite(v) || v < low || v > high;
  const list = [];
  if (bad(c.width, 6, 400)) list.push('Enter the width of the road, between 6 and 400 ft (2 and 120 m).');
  if (bad(c.setback, 0, 60)) list.push('Enter how far back people wait, between 0 and 60 ft (0 and 18 m).');
  if (bad(c.walk, 1, 300)) list.push('Enter how long WALK shows, between 1 and 300 seconds.');
  if (bad(c.flash, 0, 300)) list.push('Enter how long the hand flashes, between 0 and 300 seconds.');
  if (c.buffer !== null && bad(c.buffer, 0, 300)) list.push('Enter the steady hand time, between 0 and 300 seconds, or leave it blank.');
  return list;
}

// Time to finish crossing once WALK ends. An untimed buffer counts as the required minimum.
const clearance = (c) => c.flash + (c.buffer ?? RULE.minBuffer);

const grade = (spare) => (Math.abs(spare) < HAND_ERROR ? 'close' : spare > 0 ? 'ok' : 'short');

// Compares the crossing with the US national guidance.
function check(c) {
  const known = c.buffer !== null;
  const rule = (name, need, have, usesBuffer) => {
    const spare = have - need;
    let status = grade(spare);
    // More buffer than assumed could rescue a failing result, so don't call it.
    if (usesBuffer && !known && status !== 'ok') status = 'unknown';
    return { name, need, have, status };
  };
  const clear = clearance(c);
  return [
    rule('Time to finish after WALK ends, at 3.5 ft/s', c.width / RULE.clearSpeed, clear, true),
    rule('Total time from the waiting spot, at 3 ft/s', (c.width + c.setback) / RULE.totalSpeed, c.walk + clear, true),
    // Exactly 7 is the usual setting, so these two pass when they read as the minimum.
    { name: 'WALK shows for 7 seconds', need: RULE.minWalk, have: c.walk, status: minimum(c.walk, RULE.minWalk) },
    {
      name: 'Steady hand shows for 2 seconds before cross traffic goes',
      need: RULE.minBuffer,
      have: c.buffer,
      status: known ? minimum(c.buffer, RULE.minBuffer) : 'unknown',
    },
  ];
}

function minimum(have, need) {
  if (have >= need) return 'ok';
  return need - have < HAND_ERROR ? 'close' : 'short';
}

// How one walker does if they leave as WALK starts (early) or at its last moment (late).
function cross(c, speed) {
  const trip = (distance, start, time) => {
    const need = distance / speed;
    return { start, need, status: grade(time - need), left: Math.max(0, distance - speed * time) };
  };
  return {
    early: trip(c.width + c.setback, 0, c.walk + clearance(c)),
    late: trip(c.width, c.walk, clearance(c)),
  };
}

// The slowest pace that gets across, leaving the moment WALK shows.
const slowestPace = (c) => (c.width + c.setback) / (c.walk + clearance(c));

// Whole-second timings that would serve a given speed, never below the guidance.
function timing(c, speed) {
  const up = (x) => Math.ceil(x - 1e-9);
  const clear = up(c.width / Math.min(speed, RULE.clearSpeed));
  const total = up((c.width + c.setback) / Math.min(speed, RULE.totalSpeed));
  const walk = Math.max(RULE.minWalk, up(c.walk), total - clear);
  return { walk, clear, enough: c.walk >= RULE.minWalk && clearance(c) >= clear && c.walk + clearance(c) >= total };
}

const round = (x) => String(Math.round(x * 10) / 10);
const length = (feet, metric) => (metric ? `${round(feet / FEET_PER_METRE)} m` : `${round(feet)} ft`);

// Distance still to go. Hand timing doesn't justify tenths of a foot.
const toGo = (feet, metric) => length(metric ? feet : Math.round(feet), metric);

// A letter to whoever runs the signal, or null when no change is needed.
function letter(c, person, metric) {
  const want = timing(c, person.speed);
  if (want.enough) return null;

  const [clear, total, walk, buffer] = check(c);
  const short = [];
  if (clear.status === 'short') short.push(`The time to finish crossing after WALK ends is ${round(clear.have)} seconds. At 3.5 ft/s it should be at least ${round(clear.need)} (paragraph 7).`);
  if (total.status === 'short') short.push(`The total time is ${round(total.have)} seconds. At 3 ft/s from the waiting spot it should be at least ${round(total.need)} (paragraph 14).`);
  if (walk.status === 'short') short.push(`WALK shows for ${round(walk.have)} seconds. The guidance is 7, or as few as 4 where conditions allow (paragraphs 11 and 12).`);
  if (buffer.status === 'short') short.push(`The steady hand shows for ${round(buffer.have)} seconds before cross traffic is released. The minimum is 2 (paragraph 4).`);

  const { early } = cross(c, person.speed);
  const who = person.id === 'you' ? 'someone who walks at my pace' : `a typical ${person.name.toLowerCase()}`;
  const pace = metric ? `${(person.speed / FEET_PER_METRE).toFixed(2)} m/s` : `${person.speed.toFixed(2)} ft/s`;
  const known = c.buffer !== null;
  const slower = person.speed < RULE.clearSpeed
    ? 'Paragraph 10 says a speed below 3.5 ft/s should be considered where slower walkers or wheelchair users routinely cross. '
    : '';

  return [
    `Subject: Crossing time at ${c.name || '[crossing]'}`,
    'Hello,',
    `Please review the pedestrian signal timing at ${c.name || '[crossing]'}. I timed it by hand on [date and time], so please check my figures against your timing plan.`,
    [
      `- Road width: ${length(c.width, metric)}`,
      `- WALK: ${round(c.walk)} seconds`,
      `- Flashing hand: ${round(c.flash)} seconds`,
      `- Steady hand before cross traffic gets green: ${known ? `${round(c.buffer)} seconds` : 'not timed'}`,
    ].join('\n'),
    short.length
      ? `Some of these look shorter than the MUTCD (11th edition, Section 4I.06) calls for:\n${short.map((s) => `- ${s}`).join('\n')}`
      : null,
    early.status === 'short' && known
      ? `At ${pace}, ${who} who starts the moment WALK appears is still about ${toGo(early.left, metric)} from the far curb when cross traffic gets green.`
      : null,
    `${slower}To serve ${who} (${pace}), the signal would need about ${want.walk} seconds of WALK, then ${want.clear} seconds before cross traffic is released.`,
    'If that is too long for every cycle, paragraphs 8 and 9 describe a longer button press, or sensors, that add time only when someone needs it.',
    'Could you tell me the current timings, the walking speed they are based on, and whether they can be changed?',
    'Thank you,\n[your name]',
  ].filter(Boolean).join('\n\n');
}

if (typeof module !== 'undefined') {
  module.exports = { PEOPLE, FEET_PER_METRE, problems, clearance, check, cross, slowestPace, timing, letter, toGo };
}
