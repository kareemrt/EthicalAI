// What each state does from January 1, 2027. This is the part most likely to change.
// Sources: HFMA, Medicaid Monitor and KFF, December 2026. Links are in docs/rules.md.

const States = (() => {
  const AS_OF = 'December 21, 2026';

  const NAMES = {
    AL: 'Alabama', AK: 'Alaska', AZ: 'Arizona', AR: 'Arkansas', CA: 'California', CO: 'Colorado', CT: 'Connecticut',
    DE: 'Delaware', DC: 'District of Columbia', FL: 'Florida', GA: 'Georgia', HI: 'Hawaii', ID: 'Idaho', IL: 'Illinois',
    IN: 'Indiana', IA: 'Iowa', KS: 'Kansas', KY: 'Kentucky', LA: 'Louisiana', ME: 'Maine', MD: 'Maryland',
    MA: 'Massachusetts', MI: 'Michigan', MN: 'Minnesota', MS: 'Mississippi', MO: 'Missouri', MT: 'Montana', NE: 'Nebraska',
    NV: 'Nevada', NH: 'New Hampshire', NJ: 'New Jersey', NM: 'New Mexico', NY: 'New York', NC: 'North Carolina',
    ND: 'North Dakota', OH: 'Ohio', OK: 'Oklahoma', OR: 'Oregon', PA: 'Pennsylvania', RI: 'Rhode Island',
    SC: 'South Carolina', SD: 'South Dakota', TN: 'Tennessee', TX: 'Texas', UT: 'Utah', VT: 'Vermont', VA: 'Virginia',
    WA: 'Washington', WV: 'West Virginia', WI: 'Wisconsin', WY: 'Wyoming',
  };

  const NO_RULE = ['AL', 'FL', 'KS', 'MS', 'SC', 'TX', 'WY'];
  const ENFORCING = ['AR', 'ID', 'IN', 'IA', 'MO', 'MT', 'NE', 'ND', 'OK', 'SD', 'TN', 'UT'];

  const NOTES = {
    AK: 'Alaska has permission to start later, and does not plan to apply this rule before July 2027.',
    KY: 'Kentucky chose to wait until July 2027, but a state law says to start in January. Ask which applies to you.',
    NV: 'Nevada has asked to wait until July 2027 before ending coverage over this rule. Check that this was approved.',
    TN: 'In Tennessee this rule reaches only a small number of people, and their income already meets it.',
  };

  function status(code) {
    if (!NAMES[code]) return null;
    if (NO_RULE.includes(code)) return { kind: 'none', text: `${NAMES[code]} does not have this rule.` };
    const enforcing = ENFORCING.includes(code);
    return {
      kind: enforcing ? 'enforcing' : 'waiting',
      text: NOTES[code] || (enforcing
        ? `${NAMES[code]} is enforcing this rule now. Coverage can be refused or ended over it.`
        : `${NAMES[code]} checks this rule now, but plans not to refuse or end coverage over it until July 2027. Still answer every letter.`),
    };
  }

  return { AS_OF, NAMES, status };
})();

if (typeof module === 'object') module.exports = States;
