# Still in Time

**After a measles exposure, call the right people first, while treatment can still work.**

Someone with measles sat in a clinic waiting room. Now a nurse has a list of everyone who was there.
A vaccine can still protect them, but only within 72 hours. For babies, pregnant people and people with weak
immune systems, antibodies can help for up to 6 days. Some on the list have days left. Some have until tonight.

Still in Time turns that list into a call order, shows who will be missed, and says what would fix it.
It is one web page. It works offline, needs no install, and sends nothing anywhere.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.png">
  <img src="docs/plan-light.png" alt="A plan for an invented list on a Friday at 13:00. A red box says 6 people will miss the treatment window: 1 with no proof of immunity and 5 partly protected by one dose. It says a third caller, or opening on Saturday, would reach all 6. Below is the call order, with each person's treatment and a timeline of their window against the closed weekend.">
</picture>

## Why this matters

- The US had [9,934 confirmed measles cases in 2026](https://www.cdc.gov/measles/data-research/index.html),
  up from 2,289 in 2025, and 23 people died.
- Treatment after exposure works. In New York City's 2013 outbreak the vaccine was
  [83% effective](https://academic.oup.com/cid/article/65/11/1843/421) (95% CI 34 to 96%) among exposed children
  and teenagers, and none of those given antibodies fell ill.
- The work is heavy. That outbreak had 58 cases, [3,351 contacts and took 10,054 staff hours](https://pmc.ncbi.nlm.nih.gov/articles/PMC6143061).

The clock is easy to misread. In the example, most windows shut over a holiday weekend, so the real
deadline is Friday afternoon.

## Try it

1. Download this folder and open `index.html` in a browser.
2. Press **Show example**.

For your own list, press **Blank list**, fill it in with any spreadsheet program, save it as CSV, and press
**Open contact list**. Tick people off as you call, and the plan updates. **Save plan** before closing the page,
because nothing is kept in the browser. You can open the saved file again later.

| Column | Needed | Example | Notes |
|---|---|---|---|
| `name` | yes | `Priya Nair` | |
| `born` | yes | `1994-08-19` | |
| `exposed` | yes | `2027-01-13 09:30` | First exposure. Without a time, midnight is assumed |
| `last_exposed` | | `2027-01-15` | If exposed more than once |
| `household` | | `Nair` | People with the same household share one call. If blank, the phone number is used |
| `phone` | | `555-0102` | |
| `doses` | | `1` | Documented MMR doses. Blank means no proof |
| `last_dose` | | `2019-05-02` | |
| `weight_kg` | | `6.4` | Works out the antibody dose |
| `flags` | | `pregnant` | Any of `pregnant`, `immunocompromised` (severely), `immune` (lab-confirmed), `healthworker`, `no-mmr`, `called` |

A row it cannot read is named on the page and kept in the saved file. It is never dropped quietly.

## How it works

```mermaid
flowchart LR
    A[Contact list] --> B["<b>rules.js</b><br>Who needs what,<br>and by when?"]
    B -->|already protected| C[No urgent call]
    B -->|needs treatment| D["<b>queue.js</b><br>Who can still get<br>to an open clinic?"]
    D --> E[Call order]
    D --> F[Who will be missed]
    F --> G[Smallest fix:<br>more callers, or open a closed day]
```

**The rules** are a short list of plain `if` statements taken from CDC and state guidance. [docs/rules.md](docs/rules.md)
lists every rule, its source, and the choices made where guidance leaves room.

**The order** works in two steps:

1. Cut the working day into call slots. For each person, find the last call that still gets them a dose while the
   clinic is open and their window has not shut.
2. Starting with the highest risk, promise each person a call by then, if every earlier promise can still be kept.
   Then call in order of who runs out of time first.

So a baby with four days left waits for an adult with two hours, but is never given up to make room for them.
When every call is to a separate household, no other order gets more high-risk people in time, or more of the next group after that.
A test checks this against every possible order of 300 random lists. Shared households can make the
order slightly less than perfect.

**Why no AI model?** Each answer has to be one a nurse can check against a published page and explain over the phone.

## Structure

```
stillintime/
├── index.html          the page
├── style.css           light, dark, phone and print styles
├── src/
│   ├── rules.js        one person in, treatment and deadline out
│   ├── queue.js        call order, who is missed, smallest fix
│   ├── roster.js       reading, checking and writing CSV files
│   ├── demo.js         the invented example
│   └── app.js          connects the page to the files above
├── test/               one test file each for rules, queue and roster
└── docs/
    ├── rules.md        every rule and its source
    └── plan-*.png      screenshots
```

`rules.js`, `queue.js` and `roster.js` never touch the page, so you can read, test or reuse each on its own.
To change a clinical rule, edit `rules.js` and its row in `docs/rules.md`.

Run the tests with Node 20 or newer. There is nothing to install.

```bash
cd stillintime
node --test
```

## Limits

- **It has not been tried in a real outbreak or reviewed by a clinician.** Have one check the rules against your
  local protocol first. It supports trained staff and does not replace them.
- It follows US guidance. Other countries use different windows, doses and birth years.
- It assumes every call is answered, takes the same time, and leads to a dose. Plan for spare callers.
- It assumes the clinic keeps the same hours as the callers. A hospital giving antibodies at the weekend may do better.
- It does not track vaccine or antibody stock.
- Times are local clock times. A window that crosses a daylight saving change can be an hour out.
- The saved file holds health information. Store it as you would any patient record.
