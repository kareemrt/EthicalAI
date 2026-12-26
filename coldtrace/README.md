# Coldtrace

**The clinic fridge went wrong. Which vaccines were harmed, and which are still good?**

Coldtrace is a one-page tool for health workers. Give it the fridge's temperature log and a list of what was inside. It works out what heat and frost did to each batch, and says what to do with it.

It works offline, on any laptop or phone with a recent browser. Nothing is sent anywhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/example-dark.png">
  <img alt="Coldtrace showing seven batches sorted into set aside, shake test, use first and keep, above a chart of the fridge temperature with a long hot spell and a short freeze" src="docs/example-light.png">
</picture>

## Why it matters

A fridge alarm tells you the fridge misbehaved. It does not tell you which vaccines were hurt, and there are two ways to get that wrong:

- **Throw everything out**, and children miss doses that were still good.
- **Use everything**, and children get vaccines that no longer protect them.

Freezing is the harder one to spot. Vials carry a heat label, the vaccine vial monitor (VVM), but it [does not react to freezing](https://assets.thermofisher.com/TFS-Assets/LPD/brochures/WHO-Vaccine-IIP2015_Module2.pdf). And freezing is common: a [2007 review](https://doi.org/10.1016/j.vaccine.2007.02.052) found that 14% to 35% of fridges or transport shipments had exposed vaccine to freezing temperatures.

The example above uses invented data to show the difference:

| What happened | How it looks | What it did |
|---|---|---|
| Power cut, 2.2 days above 8 °C, peak 31 °C | A disaster | Used under 10% of heat life for every batch but one. Only oral polio took a real hit, about a third |
| Thermostat too low, 4 hours below 0 °C | A blip | Put 400 of 1,100 doses in doubt, with no sign on the VVM |

## Use it

1. Download this folder and open `index.html`. There is nothing to install.
2. Press **Show example** to look around.
3. Fill in **Stock in this fridge**, or open a stock list.
4. Press **Open fridge log** and choose the file from your temperature logger.
5. **Print** the result and keep it with the stock.

### What the answers mean

| Action | When you see it |
|---|---|
| ✕ **Do not use** | Past its expiry date |
| ! **Set aside, ask** | Enough heat to reach the VVM discard point, or frozen and the shake test can't check it |
| ⇅ **Shake test** | May have frozen. The [shake test](https://doi.org/10.2471/BLT.08.056879) can tell |
| ? **Can't tell** | The log has a gap, or a detail is missing |
| ➜ **Use first** | A quarter or more of its heat life is gone |
| ✓ **Keep** | No harm found in this log |

> [!IMPORTANT]
> **Always check the vial.** The VVM on the vial, the manufacturer's instructions and your supervisor overrule this page. Coldtrace has not been clinically validated. It helps you decide what to check, and never declares a vaccine safe.

## Your files

**Fridge log.** A CSV with a time column and a temperature column. Lines above the headings are skipped. Separate date and time columns, semicolons, decimal commas and °F (if the heading says so) all work.

```csv
time,temp_c
2026-03-02 00:00,4.8
2026-03-02 00:10,4.7
```

Dates must be year first. `03/04/2026` means different days in different countries, so Coldtrace refuses it rather than guess.

**Stock list.** Type it into the page, or open a CSV:

```csv
vaccine,doses,vvm,freeze,arrived,used_before,expires
Pentavalent,180,VVM14,shake,2026-03-02,5,2027-02-28
```

| Column | Meaning |
|---|---|
| `vvm` | Heat label type, such as `VVM14`. Ask your supplier or see the WHO product page. It varies by manufacturer |
| `freeze` | `ok`: freezing does not harm it. `shake`: harmed, and the shake test works. `hold`: harmed, and the shake test does not work |
| `arrived` | Day it went into this fridge. If blank, it is assumed to be there for the whole log |
| `used_before` | Heat life already used on arrival, in %, judged from the VVM. If blank, 0 |

The shake test was validated for vaccines with an aluminium adjuvant. If you are not sure it applies to yours, choose `hold`.

## How it works

```mermaid
flowchart LR
  A[Fridge log] --> C{For each batch,<br>while it was<br>in the fridge}
  B[Stock list] --> C
  C --> D[Heat<br>add up life used]
  C --> E[Frost<br>any reading below 0 °C]
  C --> F[Gaps<br>over 60 minutes]
  D --> G[Most serious<br>finding wins]
  E --> G
  F --> G
  G --> H[One action,<br>with reasons]
```

**Heat adds up.** WHO sets the longest time each VVM type may take to reach its discard point at fixed temperatures. A VVM14 has 14 days at 37 °C, 90 days at 25 °C and at least 3 years at 5 °C. Coldtrace joins those points with the Arrhenius rule, the standard way to describe how reactions speed up with warmth. Each reading then uses up a small share of the batch's life:

> **Heat life used** = used before arrival + sum of (time at each temperature ÷ days allowed at that temperature)

**Frost does not add up.** WHO says to check freeze-sensitive vaccines if the fridge fell below 0 °C "for any length of time", so one reading is enough.

**When in doubt, it leans to caution.** Each step counts at its warmer end. "At least 3 years" is treated as exactly 3. Faulty readings become gaps, and a gap is never reported as fine.

### Assumptions

These sit at the top of `engine.js`, so they are easy to check and change.

| Assumption | Value | Basis |
|---|---|---|
| Heat limits by VVM type | table | [WHO/PQS/E006/IN05 VP.4](https://extranet.who.int/prequal/sites/default/files/document_files/who_pqs_e006_in05_vp.4.pdf), tables 1a and 1b |
| Freeze check | below 0 °C, any length | [WHO Immunization in practice, module 2](https://assets.thermofisher.com/TFS-Assets/LPD/brochures/WHO-Vaccine-IIP2015_Module2.pdf), section 4.2 |
| Safe range | 2 to 8 °C | Same |
| Gap | over 60 minutes | Our judgement |
| "Use first" | 25% of heat life | Our judgement |

## Limits

- It knows the sensor's temperature, not the vial's. Corners of a fridge can be warmer or colder, so put the sensor where [WHO advises](https://assets.thermofisher.com/TFS-Assets/LPD/brochures/WHO-Vaccine-IIP2015_Module2.pdf).
- Twice-daily handwritten readings leave long gaps, so batches will show **Can't tell**. That is the honest answer.
- It is for unopened vials kept in a fridge. It does not cover opened or mixed vials, freezers, ultra-cold vaccines or light damage.
- It estimates when the VVM would turn, not the vaccine's actual potency.

## Codebase

```
coldtrace/
├── index.html           The page
├── style.css            Light, dark, phone and print styles
├── engine.js            All the rules: heat, frost, gaps, file reading. No page code
├── app.js               Connects the page to the engine and draws the chart
├── demo.js              The invented example
├── test/
│   └── engine.test.js   Checks the rules, including every point in WHO's table
└── docs/                Screenshots
```

There are no dependencies and no build step. To run the tests with Node 20 or later:

```bash
cd coldtrace
node --test
```
