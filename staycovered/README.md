# Stay Covered

**Find the simplest way to prove you can keep your Medicaid.**

On January 1, 2027, Medicaid in most US states began asking many adults to show 80 hours a month of work, school or
volunteering. Most of them already qualify. The danger is the paperwork.

Stay Covered asks what is true for you, finds the route with the least to prove, tells you when to reply, and prints a
one-page proof sheet to send in. It is one web page. It works offline and sends nothing anywhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/page-dark.png">
  <img src="docs/page-light.png" alt="The example, for an invented person. On the left are six months of hours and income, each with a bar showing whether it counts. On the right a green box says the answers meet the rule: September and December 2026 are enough, with 2 things to prove. Below it is the reply date, February 7, 2027, and a button to print the proof sheet.">
</picture>

## Why this matters

- **Nebraska started first, in May 2026.** Of the 533 people who lost coverage at renewal in the early data,
  [92% had not answered a request for proof](https://www.kff.org/medicaid/early-medicaid-work-requirement-insights-from-nebraska/).
  Only 8% were found not to meet the rule.
- **Arkansas tried this in 2018.** About 18,000 people lost coverage, though
  [more than 95% of those covered by the policy](https://hsph.harvard.edu/news/coverage-losses-substantial-confusion-in-arkansas-following-implementation-of-medicaid-work-requirements/)
  already met it or should have been exempt.
- **The government expects it too.** Its own
  [estimate](https://www.govinfo.gov/content/pkg/FR-2026-06-03/html/2026-11094.htm) is that 7% of people under the rule will
  lose coverage for administrative reasons even though they are doing what it asks.

The rule is also easier to meet than it sounds:

| What people hear | What the rule says |
|---|---|
| "I need 80 hours of work" | $580 of household income in the month is enough. At $15 an hour, that is 39 hours |
| "I have to prove every month" | At renewal, many people need only one or a few months, and can choose which |
| "Only paid jobs count" | Unpaid internships, trial shifts and work done for rent count too |
| "I get SNAP, so this is one more set of hours" | If SNAP work rules apply to you, this rule does not |

## Try it

1. Download this folder and open `index.html` in a browser.
2. Press **Show example**, or start filling in your own answers.
3. Press **Print proof sheet**, attach what it lists, and send it to your Medicaid office.

<p align="center"><img src="docs/proof-sheet.png" width="520" alt="The printed proof sheet. It has lines for name and case number, the two months with the rule each one meets, tick boxes for attached proof, a request that the office check its own records first, and a signature line."></p>

Nothing is kept when you close the page. **Save a copy** downloads your answers, so you can add to them each month.
Name and case number are left blank to fill in by hand.

It is made for people on Medicaid, and for the clinic staff, librarians and navigators who help them.

## How it works

```mermaid
flowchart LR
    A[Your answers] --> B{"Exempt?<br><b>rules.js</b>"}
    B -->|yes| F[Prove that once]
    B -->|no| C["Every way each month<br>could count<br><b>rules.js</b>"]
    C --> D["Pick the months with<br>the least to prove<br><b>plan.js</b>"]
    D -->|enough| G[Proof sheet and reply date]
    D -->|not enough| H[What is missing,<br>and what can still be fixed]
    F --> G
```

1. **Exemptions come first**, because one document can settle the whole question.
2. **Each month is tested every way the rule allows:** income, school, hours, seasonal average, or an event such as a hospital stay.
   For hours, it tries every mix of activities and keeps the smallest one that reaches 80.
3. **The easiest months win.** Anything that depends on a choice your state made is ranked last and labelled.

**Why no AI model?** A wrong answer here can cost someone their health coverage. Every result has to trace back to a numbered
line of the rule, and nobody should have to send their income or health details to a server to get it.

## Structure

```
staycovered/
├── index.html          the page
├── style.css           light, dark, phone and print styles
├── src/
│   ├── rules.js        the federal rule: exemptions, and ways a month can count
│   ├── plan.js         which months to prove, what is missing, reply date
│   ├── states.js       what each state is doing, with its date
│   ├── demo.js         the invented example
│   └── app.js          connects the page to the files above
├── test/               one test file each for rules, plan and states
└── docs/
    ├── rules.md        every rule, its legal source, and the choices made
    └── *.png           screenshots
```

`rules.js`, `plan.js` and `states.js` never touch the page, so each can be read, tested or reused alone. When the law changes,
[docs/rules.md](docs/rules.md) shows what to edit.

Run the tests with Node 20 or newer. There is nothing to install. They include the worked examples the government published with the rule.

```bash
cd staycovered
node --test
```

## Limits

- **It is not legal advice, and no lawyer or Medicaid office has reviewed it.** Have a legal aid group or navigator check it before using it with the public.
- **The law is moving.** The health exemption is under appeal, and states can change course. Facts were checked on January 2, 2027.
- It does not know how many months each state asks for. That is in your letter.
- It covers this one rule. You still need to meet your state's income limit and other Medicaid rules.
- It cannot confirm that a state will accept a document. It lists what the federal rule suggests is reasonable.
- It is only in English for now. Spanish should be next.
