// Made-up demo data: a boiler on a timer that cuts out overnight, plus one two-day outage.
// By mid-morning the flat is legal again, which is why a daytime inspection finds nothing.

function sampleLogs() {
  const start = Date.UTC(2026, 11, 1), STEP = 15 * 60e3;
  const stamp = t => new Date(t).toISOString().slice(0, 16).replace("T", " ");
  const indoor = ["Time,Temperature (°F)"], outdoor = ["Time,Temperature (°F)"];
  let room = 70;
  for (let i = 0; i < 21 * 96; i++) {
    const day = Math.floor(i / 96), hour = (i % 96) / 4;
    const outside = 33 + 6 * Math.sin((hour - 9) / 24 * 2 * Math.PI) + 5 * Math.sin(day * 1.3);
    if (i % 4 === 0) outdoor.push(`${stamp(start + i * STEP)},${outside.toFixed(1)}`);

    const outage = day === 12 || day === 13;
    const timerOff = (hour >= 22 || hour < 5) && day % 7 !== 5;
    const heating = !outage && !timerOff;
    // Neighbours and sunshine keep an unheated flat somewhat above the outdoor temperature.
    room += heating ? (70.5 - room) * 0.16 : (outside + 18 - room) * 0.045;
    const unplugged = day === 8 && hour >= 9 && hour < 19;
    if (!unplugged) indoor.push(`${stamp(start + i * STEP)},${(room + 0.3 * Math.sin(i * 2.4)).toFixed(1)}`);
  }
  return { indoor: indoor.join("\n"), outdoor: outdoor.join("\n") };
}

if (typeof module !== "undefined") module.exports = { sampleLogs };
