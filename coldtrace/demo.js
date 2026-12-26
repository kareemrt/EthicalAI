// An invented fridge and stock list, so the page has something to show.
// Two things go wrong: a 52-hour power cut, then a thermostat turned too low.
(function (root) {
  "use strict";

  function log() {
    const start = Date.UTC(2026, 2, 2), step = 10 * 60e3, perHour = 6;
    const lines = ["time,temp_c"];
    let c = 5;
    for (let i = 0; i <= 14 * 24 * perHour; i++) {
      const h = i / perHour;
      const outside = 29 + 4 * Math.sin(((h - 9) / 24) * 2 * Math.PI);
      const powerCut = h >= 80 && h < 132;
      const tooLow = h >= 246 && h < 251;
      const target = powerCut ? outside : (tooLow ? -2 : 4.6) + 0.7 * Math.sin(h * 2.1);
      const hoursToFollow = powerCut ? 7 : 1.5;
      c += (target - c) / (hoursToFollow * perHour);
      lines.push(`${new Date(start + i * step).toISOString().slice(0, 16).replace("T", " ")},${c.toFixed(1)}`);
    }
    return lines.join("\n");
  }

  const stock = `vaccine,doses,vvm,freeze,arrived,used_before,expires
Oral polio,200,VVM2,ok,2026-03-02,10,2026-09-30
Measles-rubella,150,VVM14,ok,2026-03-02,5,2027-01-31
BCG,200,VVM14,ok,2026-03-02,5,2027-04-30
Pentavalent,180,VVM14,shake,2026-03-02,5,2027-02-28
Hepatitis B,120,VVM30,shake,2026-03-02,5,2027-06-30
Inactivated polio,100,VVM7,hold,2026-03-02,5,2026-12-31
Hepatitis B (new),150,VVM30,shake,2026-03-13,0,2027-10-31`;

  const api = { log, stock };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.ColdtraceDemo = api;
})(this);
