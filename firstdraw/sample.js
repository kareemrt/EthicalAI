/* An invented school. Each tap shows a different case the planner has to handle. */
(function (root) {
  const SAMPLE = `outlet,area,use,people,date,hours,fix,first,flush
Fountain E1,East wing,drink,120,2026-11-07,12,,18,<1
Fountain E2,East wing,drink,90,2026-11-07,12,,3.1,
Bottle filler E3,East wing,drink,150,2026-11-07,12,,<1,
Fountain W1,West wing,drink,110,2026-11-07,13,,22,9
Fountain W2,West wing,drink,80,2026-11-07,13,,7.5,6.8
Room 14 sink,West wing,drink,26,,,,,
Restroom W sink,West wing,wash,200,2026-11-07,13,,31,2
Fountain G1,Gym,drink,60,2026-11-07,14,,19,1.4
Fountain G1,Gym,drink,60,2026-11-21,12,aerator,1.2,
Bottle filler G2,Gym,drink,140,2026-11-07,3,,4,
Prep sink K1,Kitchen,cook,300,2026-11-07,12,,<1,
Kettle tap K2,Kitchen,cook,300,2026-11-07,12,,11,
Fountain L1,Library,drink,40,2026-11-07,12,,12,1.1
Fountain L1,Library,drink,40,2026-12-05,,fixture,,
Fountain A1,Office,drink,15,2026-11-07,12,,8,
Fountain A1,Office,drink,15,2026-11-21,12,,2,
`;
  if (typeof module !== "undefined") module.exports = SAMPLE;
  else root.SAMPLE = SAMPLE;
})(this);
