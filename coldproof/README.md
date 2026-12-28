# Coldproof

**Turn a cheap thermometer's log into heat-law evidence, and find out when an inspector should come.**

Many cities set a minimum indoor temperature for rented homes in winter. Proving a breach is hard, because the inspector sees one moment. If the boiler cuts out at night and is back by breakfast, a daytime visit finds a warm room.

![Coldproof report for a made-up apartment: below the legal limit on 19 of 21 days, mostly between 2 am and 5 am, with a two-day outage](docs/report.png)

*Made-up demo data. The boiler shuts off overnight, so almost every breach happens while no inspector is there.*

## Why it matters

New York City publishes the most detail on this:

- Tenants filed an average of **203,920** heat complaints a year in the 2022–2024 heat seasons. From 2017 to 2024, **about 3%** led to a violation ([NYC Comptroller](https://comptroller.nyc.gov/reports/turn-up-the-heat-2025-update/)).
- The median wait for a first inspection was just under two days. In one cold spell, about 2,000 inspections found no violation, most likely because it was not cold enough when the inspector arrived ([City Limits](https://citylimits.org/how-nyc-closed-tens-of-thousands-of-no-heat-complaints-without-conducting-an-inspection/)).

Not every complaint without a violation was a missed one: heat is often restored first. But a tenant with a log can show what happened between visits.

## Use it

1. Put a logging thermometer in your coldest room, away from windows and heaters. Any model that exports CSV should work.
2. Download this folder and open `index.html` in a browser. There is nothing to install.
3. Choose your city or state and add the log. **Try it with made-up data** shows a full example.

You get:

| | |
|---|---|
| **A finding** | How many days, how many hours and how cold |
| **Inspection hours** | The three hours your home is most reliably too cold |
| **An hour-by-hour chart** | Every breach, and every gap in the log |
| **A letter** | Dates, readings and the rule, ready to copy or print |

New York City's daytime limit applies only when it is below 55°F outside, so daytime breaches there also need outdoor temperatures. The page links to a free download for your dates.

**Your log stays on your device.** The page's security policy blocks it from making network requests.

## Rules included

| Place | Season | Day | Night |
|---|---|---|---|
| [New York City](https://www.nyc.gov/site/hpd/services-and-information/heat-and-hot-water-information.page) | Oct 1 – May 31 | 68°F, 6 am – 10 pm, if below 55°F outside | 62°F |
| [Chicago](https://chicago.gov/city/en/depts/bldgs/supp_info/chicago-heat-ordinance.html) | Sep 15 – Jun 1 | 68°F, 8:30 am – 10:30 pm | 66°F |
| [Massachusetts](https://www.law.cornell.edu/regulations/massachusetts/105-CMR-410-180) | Sep 15 – May 31 | 68°F, 7 am – 11 pm | 64°F |

Checked in December 2026. Chicago's own page could not be opened directly, so its figures come from a search summary of city sources and a [Chicago Bar Association article](https://cbaatthebar.chicagobar.org/2026/09/08/heat-season-is-upon-us-walking-through-chicagos-heat-ordinance/). Confirm the current rule before relying on it.

## How it decides

Evidence that overclaims gets thrown out, so every doubt goes against the tenant's count.

```mermaid
flowchart LR
  A[Reading] --> B{Below the limit by more<br/>than the sensor error?}
  B -- no --> L[Not counted]
  B -- yes --> C{Does the limit depend<br/>on outdoor temperature?}
  C -- no --> E{Cold for an hour<br/>or more, no gaps?}
  C -- "yes, mild outside" --> L
  C -- "yes, no data" --> U[Shown as unproven]
  C -- "yes, cold outside" --> E
  E -- no --> L
  E -- yes --> P[Cold period]
```

- **Thermometer error** is 1°F unless you change it. In New York at night, that means below 61°F, not 62°F.
- **Gaps are never filled in.** Time counts only when the readings at both ends are too cold.
- **One hour** is this tool's own minimum, to rule out an open window. The laws do not set one.
- **Impossible readings**, such as −40°F from a dying battery, are dropped and reported.
- **Logs in UTC are refused**, because they would shift night into day.
- **Inspection hours** use the last 14 days of the log, so an old, fixed fault does not mislead.

## Code

```
coldproof/
├── index.html   Page structure and security policy
├── style.css    Light, dark, phone and print styles
├── rules.js     Heat rules as plain data
├── core.js      Reads logs, applies a rule, writes the letter
├── sample.js    Made-up demo data
├── app.js       Connects the page to core.js and draws the chart
├── test.js      Tests for the rules, the parser and the doubtful cases
└── docs/        Image for this README
```

```mermaid
flowchart LR
  CSV[Your CSV] --> parseLog --> analyse --> Page[Chart, table, inspection hours]
  Rules[rules.js] --> analyse --> letter --> Print[Copy or print]
```

There are no dependencies and no build step. Tests need Node 18 or later: `node --test`.

**To add a place**, add one entry to `rules.js` with its season, limits and official source, then a line in the day/night test. Seasons must span New Year. Philadelphia was left out because its outdoor-temperature condition could not be confirmed.

## Limits

- It organises evidence. It is not legal advice, and an inspector or judge decides what counts as a violation.
- It cannot tell where the thermometer was. Photograph it in place, and take a second photo beside the inspector's thermometer.
- It covers air temperature, not hot water.
- It does not model Chicago's lower limits for buildings with one shared heating-and-cooling system.
- The linked outdoor data is a weather-model estimate for central Manhattan, not an official station reading, and the latest few days may be missing.
- It has been tested with generated logs in common formats, not with real exports from specific thermometer brands.
