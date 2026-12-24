# Holdover

**When the power goes out, how long can someone on home oxygen safely stay put?**

Holdover is a one-page planner for people who rely on powered medical devices at home, and for whoever looks after them. Enter the devices and batteries you have. It tells you how long they will really last, what to unplug, and what time to leave.

It works offline, prints on paper, and sends nothing anywhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.png">
  <img alt="Holdover showing an example household: not covered, leave by Wed 11:43 PM, with a timeline and a list of what to unplug" src="docs/plan-light.png">
</picture>

## Why it matters

- Over 3 million people on Medicare in the US have a claim for electricity-dependent medical equipment ([HHS emPOWER](https://empowerprogram.hhs.gov/about.html)).
- A 2020 review of outage research found that studies "consistently pointed to elevated risk" for people who rely on such equipment ([Casey et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC7749027/)).
- The usual sum, capacity ÷ watts, is too hopeful. It leaves out conversion losses, the inverter's own draw, start-up surges, everything else plugged in, and the time it takes to get somewhere with power.

In the example above, that sum gives a 2,000 Wh battery and a 300 W concentrator **6 h 40 min**. Holdover gives the battery about **5 h**, and shows that the fridge alone costs an hour.

## Use it

Download this folder and open `index.html`. There is nothing to install and no internet is needed.

1. Add your devices. Take the watts from the label, or multiply volts by amps.
2. Tick **Can't go without this** for the essential ones.
3. Add your batteries and how long the trip to a powered place takes.
4. **Print the plan** and keep it by the device, because your phone may be flat when you need it.

Do this before an outage, not during one.

## How it works

```mermaid
flowchart LR
  A[Devices<br>batteries<br>travel time] --> B{Anything<br>missing?}
  B -- yes --> C[Ask for it.<br>Never guess]
  B -- no --> D[Simulate the outage<br>in 5-minute steps]
  D --> E{Essentials covered,<br>with margin?}
  E -- yes --> F[Stay put.<br>Keep the extras<br>that still fit]
  E -- no --> G[Unplug all extras.<br>Leave by this time]
```

At each step, essential devices choose a battery first. A battery counts only if it has the charge left and can handle the device's starting watts. A device's own backup, such as an oxygen cylinder, is saved until last because it can go with you.

> **Leave by** = power-cut time + (runtime of essentials × 0.8) − travel time

### Assumptions

These sit at the top of `engine.js`, so they are easy to check and change.

| Assumption | Value | Basis |
|---|---|---|
| Rated capacity that reaches the socket | 80% | Judgement. Reviewers report from under 70% to over 90% |
| Inverter's own draw while running | 10 W | Judgement. Reported figures run from about 2 to 20 W |
| Share of runtime to plan on | 80% | Judgement. Covers ageing, cold and wrong labels |
| Cylinder factors (D / E / M) | 0.16 / 0.28 / 1.56 L per psi | [Standard factors](https://www.respiratorytherapyzone.com/?p=332520), stopping at 200 psi |
| Device presets | varies | Rough starting points. **Always replace them with your device's label** |

## Codebase structure

```
holdover/
├── index.html           Page layout and safety advice
├── style.css            Light, dark, phone and print styles
├── engine.js            All the maths. Pure functions, no page or network access
├── presets.js           Typical device watts and the example household
├── app.js               Connects the form to the engine and draws the answer
├── test/
│   └── engine.test.js   Engine tests, run by Node's built-in runner
└── docs/                Screenshots used here
```

```mermaid
flowchart LR
  presets.js --> app.js
  engine.js --> app.js
  app.js <--> index.html
  engine.js --> T[test/engine.test.js]
```

| To change… | Edit |
|---|---|
| Losses or the safety margin | `ASSUMPTIONS` in `engine.js` |
| How batteries are shared out | `simulate()` in `engine.js` |
| What gets kept or unplugged | `plan()` in `engine.js` |
| The device menu | `DEVICES` in `presets.js` |
| Wording of the answer | `verdict()` in `app.js` |

There are no dependencies and no build step. To run the tests (Node 18 or later):

```sh
cd holdover && node --test
```

## Limits

- **It is an estimate, not medical advice.** If someone is struggling to breathe, call your emergency number.
- It has not been reviewed by clinicians or tested with patients. That should happen before any organisation hands it out.
- An old or cold battery can fall outside the margin. Test yours while the mains is on.
- Recharging from solar, a car or a generator is not modelled, so real time may be longer.
- When several essential devices share batteries, the split is sensible but not always the best possible.
- Cylinder times assume continuous flow. Pulse-dose regulators differ.
- **Privacy:** entries are saved only in your browser. On a shared computer, clear them when you finish.
