// Minimum-heat rules. Each place is plain data, so adding one needs no new logic.
// Times are minutes after midnight, temperatures °F, season dates MMDD (inclusive).
// `outdoorBelow` means the daytime limit only applies when it is colder than that outside.

const RULES = {
  nyc: {
    name: "New York City",
    season: [1001, 531],
    day: { from: 6 * 60, to: 22 * 60, limit: 68, outdoorBelow: 55 },
    night: { limit: 62 },
    text: "October 1 to May 31: at least 68°F from 6 am to 10 pm when it is below 55°F outside, and at least 62°F from 10 pm to 6 am whatever the weather.",
    measure: "Inspectors measure the coldest room you identify (not a bathroom or kitchen), with windows closed and no other heater running. Log under the same conditions.",
    source: "https://www.nyc.gov/site/hpd/services-and-information/heat-and-hot-water-information.page",
    weatherAt: [40.78, -73.97],
  },
  chicago: {
    name: "Chicago",
    season: [915, 601],
    day: { from: 8 * 60 + 30, to: 22 * 60 + 30, limit: 68 },
    night: { limit: 66 },
    text: "September 15 to June 1: at least 68°F from 8:30 am to 10:30 pm, and at least 66°F from 10:30 pm to 8:30 am.",
    measure: "Measure with windows and doors closed; portable heaters do not count as heat. Buildings with one shared heating-and-cooling system have lower limits at the start and end of the season, which this tool does not model.",
    source: "https://chicago.gov/city/en/depts/bldgs/supp_info/chicago-heat-ordinance.html",
  },
  massachusetts: {
    name: "Massachusetts",
    season: [915, 531],
    day: { from: 7 * 60, to: 23 * 60, limit: 68 },
    night: { limit: 64 },
    text: "September 15 to May 31: at least 68°F from 7 am to 11 pm, and at least 64°F overnight (105 CMR 410.180).",
    measure: "Measure five feet above the floor, more than five feet from the exterior wall.",
    source: "https://www.law.cornell.edu/regulations/massachusetts/105-CMR-410-180",
  },
};

if (typeof module !== "undefined") module.exports = { RULES };
