// Starting points only. Draw varies by model and setting, so the page always asks
// people to replace these with the figure on the device label or a plug-in meter.
// `startWatts` allows for motors that briefly draw about twice their running power.
(function (root) {
  "use strict";
  const DEVICES = [
    { name: "Oxygen concentrator (home, 5 L)", watts: 350, startWatts: 700, critical: true },
    { name: "Oxygen concentrator (portable)", watts: 100, critical: true },
    { name: "Ventilator", watts: 150, critical: true },
    { name: "CPAP, humidifier off", watts: 30, critical: true, from: 22, to: 7 },
    { name: "CPAP, humidifier on", watts: 55, startWatts: 104, critical: true, from: 22, to: 7 },
    { name: "Feeding pump", watts: 15, critical: true },
    { name: "Air mattress pump", watts: 20, critical: true },
    { name: "Fridge", watts: 80, startWatts: 600 },
    { name: "Wi-Fi router", watts: 10 },
    { name: "Phone charging", watts: 10 },
    { name: "LED lamp", watts: 8, from: 17, to: 23 },
    { name: "Television", watts: 90, from: 18, to: 22 },
    { name: "Something else", watts: null },
  ];
  // A fictional household, shown on first visit.
  const EXAMPLE = {
    outageHours: 12, travelHours: 0.75,
    devices: [
      { name: "Oxygen concentrator", watts: 300, startWatts: 600, critical: true, backupHours: 3 },
      { name: "Phone charging", watts: 10 },
      { name: "Fridge", watts: 80, startWatts: 600 },
      { name: "Television", watts: 90, from: 18, to: 22 },
    ],
    batteries: [{ name: "Power station", ratedWh: 2000, maxWatts: 2000, chargePct: 100 }],
    contacts: "",
  };
  const api = { DEVICES, EXAMPLE };
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.HoldoverPresets = api;
})(typeof self === "undefined" ? this : self);
