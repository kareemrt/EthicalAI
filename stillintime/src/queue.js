// Puts phone calls in the order that protects the most people, highest risk first.
//
// The working day is cut into equal call slots. Each person has a last useful slot: the last
// call that still gets them to an open clinic before their window shuts. One call covers a household.

const Queue = (() => {
  const DAY = 24 * 3600e3;
  const startOfDay = (t) => Math.floor(t / DAY) * DAY;

  // hours = { open, close } in ms after midnight, closedDays = weekday numbers (0 is Sunday),
  // closedDates and openDates = Sets of midnights. openDates wins.
  function isOpenDay(day, hours) {
    if (hours.openDates?.has(day)) return true;
    return !hours.closedDays.has(new Date(day).getUTCDay()) && !hours.closedDates.has(day);
  }

  // The first open moment at or after t.
  function nextOpen(t, hours) {
    for (let day = startOfDay(t), i = 0; i < 60; day += DAY, i++) {
      if (!isOpenDay(day, hours)) continue;
      const moment = Math.max(t, day + hours.open);
      if (moment < day + hours.close) return moment;
    }
    return Infinity;
  }

  // Call slots from now on, each with the earliest time a dose could follow it.
  function makeSlots(opts, calls) {
    const { now, callMinutes, leadHours, callers, hours } = opts;
    const length = callMinutes * 60e3;
    const slots = [];
    for (let day = startOfDay(now), i = 0; i < 365; day += DAY, i++) {
      if (i > 7 && slots.length * callers >= calls) break;
      if (!isOpenDay(day, hours)) continue;
      for (let t = Math.max(now, day + hours.open); t + length <= day + hours.close; t += length) {
        slots.push({ start: t, doseAt: nextOpen(t + length + leadHours * 3600e3, hours) });
      }
    }
    return slots;
  }

  function lastUsefulSlot(slots, deadline) {
    let last = -1;
    while (last + 1 < slots.length && slots[last + 1].doseAt <= deadline) last++;
    return last;
  }

  // Can every household be called by its due slot? True if, for each slot,
  // no more calls are due by then than the callers can make.
  function fits(dueCounts, callers) {
    let due = 0;
    for (let i = 0; i < dueCounts.length; i++) {
      due += dueCounts[i];
      if (due > callers * (i + 1)) return false;
    }
    return true;
  }

  // people: [{ household, tier, deadline }]. Returns one result per person, in the same order:
  // { call, doseAt, outcome }, where outcome is "in time", "missed" (not enough callers),
  // "unreachable" (no clinic open before the window shuts) or "expired".
  function schedule(people, opts) {
    const households = new Map();
    for (const p of people) {
      const h = households.get(p.household) ?? { due: Infinity, tier: 9, deadline: Infinity };
      h.tier = Math.min(h.tier, p.tier);
      h.deadline = Math.min(h.deadline, p.deadline);
      households.set(p.household, h);
    }
    const slots = makeSlots(opts, households.size);
    const last = people.map((p) => lastUsefulSlot(slots, p.deadline));

    // Promise a place to the highest risk first, and only if every earlier promise still holds.
    const dueCounts = new Array(slots.length).fill(0);
    const byRisk = people.map((_, i) => i).sort((a, b) =>
      people[a].tier - people[b].tier || people[a].deadline - people[b].deadline || a - b);
    for (const i of byRisk) {
      const h = households.get(people[i].household);
      if (last[i] < 0 || last[i] >= h.due) continue;
      if (h.due < Infinity) dueCounts[h.due]--;
      dueCounts[last[i]]++;
      if (fits(dueCounts, opts.callers)) { h.due = last[i]; continue; }
      dueCounts[last[i]]--;
      if (h.due < Infinity) dueCounts[h.due]++;
    }

    // Soonest due goes first. Households with no promise follow.
    const order = [...households.values()].sort((a, b) =>
      (a.due === b.due ? 0 : a.due - b.due) || a.tier - b.tier || a.deadline - b.deadline);
    return place(people, order, households, slots, last, opts);
  }

  // The same calls made in the order the list arrived, for comparison.
  function listOrder(people, opts) {
    const households = new Map(people.map((p) => [p.household, {}]));
    const slots = makeSlots(opts, households.size);
    const last = people.map((p) => lastUsefulSlot(slots, p.deadline));
    return place(people, [...households.values()], households, slots, last, opts);
  }

  function place(people, order, households, slots, last, opts) {
    order.forEach((h, i) => { h.slot = Math.floor(i / opts.callers); });
    return people.map((p, i) => {
      const { slot } = households.get(p.household);
      const outcome =
        p.deadline <= opts.now ? "expired" :
        last[i] < 0 ? "unreachable" :
        slot <= last[i] ? "in time" : "missed";
      return { call: slots[slot]?.start ?? null, doseAt: slots[slot]?.doseAt ?? null, outcome };
    });
  }

  const count = (results, outcome) => results.filter((r) => r.outcome === outcome).length;

  // The fewest callers that leave nobody missed. One caller per household always does.
  function callersNeeded(people, opts) {
    let low = 1, high = Math.max(1, new Set(people.map((p) => p.household)).size);
    while (low < high) {
      const mid = (low + high) >> 1;
      if (count(schedule(people, { ...opts, callers: mid }), "missed")) low = mid + 1;
      else high = mid;
    }
    return low;
  }

  // The closed day in the coming week whose opening gets the most extra people in time, or null.
  function bestDayToOpen(people, opts) {
    const before = count(schedule(people, opts), "in time");
    let best = null;
    for (let i = 0; i < 7; i++) {
      const day = startOfDay(opts.now) + i * DAY;
      if (isOpenDay(day, opts.hours)) continue;
      const hours = { ...opts.hours, openDates: new Set([day]) };
      const gained = count(schedule(people, { ...opts, hours }), "in time") - before;
      if (gained > (best?.gained ?? 0)) best = { day, gained };
    }
    return best;
  }

  return { schedule, listOrder, callersNeeded, bestDayToOpen, isOpenDay, count, startOfDay };
})();

if (typeof module !== "undefined") module.exports = Queue;
