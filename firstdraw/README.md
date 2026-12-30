# firstdraw

**Turn a school's lead test results into an ordered list of taps to fix.**

A lab sends back a spreadsheet of numbers. Someone at the school then has to work out which taps to close, what to repair, and what to tell families. firstdraw does that sorting. It runs in a browser, needs no install, and sends nothing anywhere.

![The report for an invented school: six taps over the limit, three areas with no cleared drinking tap, and the first fixes to make](docs/report.png)

## Why it matters

- No level of lead in a child's blood is known to be safe.
- A US government survey estimated that [43% of school districts](https://www.gao.gov/products/gao-18-382) tested their drinking water for lead in 2016 or 2017. No federal law made them.
- One sample can mislead. Lead comes loose in bursts. In [one simulation](https://pmc.ncbi.nlm.nih.gov/articles/PMC10907284/), a single round of home sampling found 6% of the homes that had a lead spike at some point in 15 rounds.
- The wrong repair wastes money. A new fountain does nothing about lead in the pipe behind it.

## Use it

1. Download this folder and open `index.html`. An example loads first.
2. Choose **Open CSV**, or **Start blank** and paste rows in.
3. Pick your lead limit. Check your state's rules, because limits differ.
4. Print the plan, and copy the draft letter to families.

The page saves nothing. Keep your CSV.

### Your CSV

One row per visit to a tap. List untested taps too, with the results left blank.

| Column | What to write | Example |
|---|---|---|
| `outlet` | A unique name for the tap | `Fountain W1` |
| `area` | Wing, floor or building | `West wing` |
| `use` | `drink`, `cook` or `wash` | `drink` |
| `people` | Rough number of users a day (optional) | `110` |
| `date` | Date of the sample or fix | `2026-11-07` |
| `hours` | How long the water sat before sampling (optional) | `13` |
| `fix` | Work done just before this sample: `aerator`, `fixture`, `filter` or `pipe` | `filter` |
| `first` | First-draw result in ppb | `22` or `<1` |
| `flush` | Result after 30 seconds of running, in ppb | `9` |

If any row can't be read, firstdraw names it and shows no plan. A skipped row could hide a bad tap.

## How it decides

```mermaid
flowchart TD
    A[Results since the last logged fix] --> B{Any result over the limit?}
    B -- yes --> H[Over limit: keep off]
    B -- no --> C{Any records at all?}
    C -- no --> U[Not tested]
    C -- yes --> D{Valid low first draw,<br/>and pipes not still in doubt?}
    D -- no --> R[Retest]
    D -- yes --> L[At or under limit]
    H --> S{Was a flush sample taken?}
    S -- no --> S0[Take one]
    S -- "yes, low" --> S1[Lead is in the fixture]
    S -- "yes, high" --> S2[Lead is in the pipes,<br/>or in both]
```

| Rule | Reason |
|---|---|
| A high result stands until a fix is logged **and** a later sample is low | One lucky sample proves nothing |
| A low result after under 8 hours of sitting doesn't count | Lead needs time to build up, so the result may be too low |
| `<10` can't pass a limit of 5 | The lab couldn't measure that low |
| After high pipe results, a new fixture needs a new flush sample | The fixture isn't what was leaching |
| Areas with no cleared drinking tap come first | Closing taps shouldn't leave children with no water |
| Then taps are ordered by people × ppb | This is for ordering only. It is not a dose |
| Hand-washing taps come after drinking and cooking taps | Lead is mainly a risk when swallowed |

Two or more taps with high flush samples in one area suggest a shared pipe. If every flushed tap is high, across at least three taps and two areas, firstdraw suggests calling the water utility about the service line.

![Each tap's first draw and 30-second result on a log scale, against the 5 ppb limit](docs/chart.png)

## Codebase

```
firstdraw/
├── index.html   Page layout, and the rule that blocks all network requests
├── core.js      All the logic: read → judge → advise → plan → letter
├── app.js       Connects the page to core.js and draws the report
├── style.css    Light, dark, phone and print styles
├── sample.js    An invented school that shows each kind of case
├── test.js      Tests for the logic
└── docs/        Screenshots
```

```mermaid
flowchart LR
    CSV[CSV text] --> parse --> plan --> app[app.js: report]
    judge --> plan
    advise --> plan
    plan --> letter --> app
```

`core.js` never touches the page, so every rule can be tested alone. To change a rule, start with `judge()`. To change the advice, see `nextStep()`.

There are no dependencies and no build step. With Node 20 or later, run the tests with:

```
node --test
```

## Limits

- **It doesn't certify that water is safe.** It sorts the results you give it.
- **It isn't legal advice.** The steps follow EPA's voluntary guidance. Your state may require other steps, deadlines or notices.
- **The source is a strong clue, not proof.** 30 seconds may not clear a long pipe or a chilled fountain. Ask a plumber before opening walls.
- **It covers lead only.** It says nothing about copper, bacteria or other contaminants.
- **It hasn't been tried in a real school yet.** The example data is invented.

## Sources

- EPA, *3Ts for Reducing Lead in Drinking Water*: [sampling (module 5)](https://www.epa.gov/system/files/documents/2021-07/module_5_sampling.pdf) and [fixing (module 6)](https://www.epa.gov/system/files/documents/2021-07/module_6_remediation.pdf). These give the two-step sampling, the 8 to 18 hour wait, the filter standard and the retest after every fix.
- The 5 ppb option matches [New York's school limit](https://www.nrdc.org/bio/joan-leary-matthews/gov-hochul-signs-bill-safer-drinking-water-schools). The 1 ppb option matches the American Academy of Pediatrics goal for school fountains, [as cited in this study](https://pmc.ncbi.nlm.nih.gov/articles/PMC9528649).
- The "stands until fixed" rule, the ordering and the shared-pipe hints are this project's own choices.
