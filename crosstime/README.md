# crosstime

**Check whether a walk signal gives everyone enough time to cross.**

Stand at a crossing and tap your phone as the signal changes. crosstime shows who would still be in the road when cross traffic gets its green light. It then drafts a letter asking the city for more time. It has no install, no account and no tracking.

![Report for an invented 80 ft crossing. It meets the US guidance, yet a typical person using a walker is still 22 ft from the curb when cross traffic gets green](docs/report.png)

## Why it matters

Walk signals are timed for an assumed walking speed. US guidance uses 3.5 feet per second to finish crossing after WALK ends. Many people are slower:

| | Average speed |
|---|---|
| Average adult | 4.00 ft/s |
| Wheelchair user | 3.55 ft/s |
| **US guidance** | **3.50 ft/s** |
| Older adult | 2.80 ft/s |
| Cane or crutch user | 2.62 ft/s |
| Person using a walker | 2.07 ft/s |

- A signal can follow the guidance and still leave people in the road. The example above does.
- In England, where crossings assumed 1.2 m/s (3.9 ft/s), [84% of men and 93% of women aged 65 and over](https://researchonline.lshtm.ac.uk/id/eprint/1726195) either walked slower than that or couldn't safely take the walking test.
- The guidance already says slower speeds should be considered where slower people routinely cross. Someone has to point out where that is.

## Use it

1. Download this folder and open `index.html`. To use it on a phone, put the folder on any static web host, such as GitHub Pages.
2. **Time the signal.** Stay on the sidewalk and tap four times: WALK appears, the hand flashes, the hand goes steady, cross traffic gets green.
3. **Measure the road**, curb to curb. The measuring tool in an online map is safest.
4. Read the result, then copy the letter.

You can also add your own pace, or a relative's, by timing a 20 ft walk.

Your numbers stay in the page address, so you can bookmark a crossing or reload without losing it. Anyone you send that link to can see them.

## How it decides

```mermaid
flowchart LR
    W["WALK<br/>start crossing"] --> F["Flashing hand<br/>finish crossing"] --> S["Steady hand<br/>last few seconds"] --> G["Cross traffic<br/>gets green"]
```

| Check | Rule | Source |
|---|---|---|
| Time to finish | Flashing + steady ≥ road width ÷ 3.5 ft/s | Paragraph 7, guidance |
| Total time | WALK + flashing + steady ≥ (road width + distance to the waiting spot) ÷ 3 ft/s | Paragraph 14, guidance |
| WALK | At least 7 seconds, or as few as 4 in some places | Paragraphs 11 and 12, guidance |
| Steady hand | At least 2 seconds | Paragraph 4, required |

Paragraph numbers refer to Section 4I.06 of the MUTCD, the US national manual for traffic signals.

crosstime avoids claiming more than a hand timing can show:

- **Within 1 second is "too close to call".** Reaction time alone can be that big. The WALK and steady hand checks pass when they read as the minimum or more.
- **If you didn't time the steady hand, those checks say so.** The chart then assumes the 2 second minimum. The letter doesn't claim a failure that depends on it.
- **The letter asks the city to check** the figures against its own timing plan.

![The same crossing for people who step off as WALK ends: a vertical line marks when cross traffic gets green, and red shows time still spent in the road](docs/late.png)

## Codebase

```
crosstime/
├── index.html   Page layout, and the rule that blocks all network requests
├── core.js      All the logic: speeds, checks, crossing times, letter
├── app.js       Form, stopwatch and report. Connects the page to core.js
├── style.css    Light, dark, phone and print styles
├── test.js      Tests for core.js
└── docs/        Screenshots
```

```mermaid
flowchart LR
    form["Taps or typing"] --> read["app.js<br/>readForm"] --> problems
    subgraph core.js
      problems --> check["check<br/>against the guidance"]
      problems --> cross["cross<br/>person by person"]
      problems --> timing["timing<br/>seconds to ask for"]
      check --> letter
      cross --> letter
      timing --> letter
    end
    check --> report["app.js<br/>draw"]
    cross --> report
    timing --> report
    letter --> report
```

| To change | Edit |
|---|---|
| Walking speeds | `PEOPLE` in `core.js` |
| Rules, for example for another country | `RULE` and `check()` in `core.js` |
| The letter | `letter()` in `core.js` |

There are no dependencies and no build step. With Node 20 or later, run the tests with:

```
node --test
```

## Limits

- **It hasn't been tried at a real crossing yet.** The example is invented.
- **It isn't an engineering study or legal advice.** Your state may have its own version of the rules.
- **The speeds are averages.** Many people in each group are slower, and the figures come from older US teaching material.
- **It doesn't predict crashes.** Most US pedestrian deaths happen away from intersections: [74% in 2023](https://crashstats.nhtsa.dot.gov/Api/Public/ViewPublication/813727). Turning cars and missing crossings need other fixes.
- **Longer crossings have a cost.** Everyone else waits longer, including people on foot. The letter suggests a longer button press or sensors as another option.
- **Signals can change through the day.** Time yours more than once, including at a busy hour.

## Sources

- [MUTCD 11th edition, Part 4](https://mutcd.fhwa.dot.gov/pdfs/11th_Edition/part4.pdf), Section 4I.06, pages 722 to 726. Every timing rule comes from here.
- [FHWA-HRT-05-100, Lesson 8](https://www.fhwa.dot.gov/publications/research/safety/pedbike/05085/pptchapt8.cfm), for the walking speeds.
- Asher and others, [*Most older pedestrians are unable to cross the road in time*](https://researchonline.lshtm.ac.uk/id/eprint/1726195), using 2005 survey data from England.
- The 1 second margin is this project's own choice.
