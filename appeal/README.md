# appeal

**An algorithm said no. Here's how to make a human look again.**

`appeal` helps people contest automated decisions: a loan refusal from a scoring model, a CV screened out by a hiring tool, an account banned by automated moderation. It finds the legal rights that apply where you live, drafts a request that cites the right law, works out when the organisation has to reply, and tells you where to escalate if it doesn't.

It runs in a terminal or as a single offline web page. It needs no dependencies, makes no network calls, and has no accounts.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/screenshot-dark.png">
    <img src="docs/screenshot-light.png" alt="The appeal web page. On the left you choose your region and the kind of decision, pick a matching right and fill in the facts. On the right, the finished letter and its reply-by date." width="820">
  </picture>
</p>

---

## Why this exists

Automated systems now make or shape decisions about credit, jobs, housing, insurance, benefits and online speech. The law often gives the people affected real rights: an explanation, a human review, the data the decision was based on. Few people use them, for three reasons:

| Barrier | What `appeal` does |
|---|---|
| **You don't know the right exists.** Rights are spread across GDPR articles, US federal regulations, state AI acts and city laws. | `appeal rights --where us-ca --about credit` lists only the rights that apply to your situation, in plain language. |
| **You don't know what to write.** A vague complaint is easy to ignore. A request that cites *12 CFR 1002.9(b)(2)* is not. | Produces a complete letter with the legal basis, numbered requests and a reply-by date. You can add your own point of view. |
| **Deadlines go by.** Organisations count on people forgetting. | Works out the response deadline (calendar months for GDPR, days for US law) and keeps a local ledger that flags overdue replies and names the regulator to escalate to. |

## What it covers

Nine rights across six jurisdictions, stored in one reviewable data file ([`appeal/data/rights.json`](appeal/data/rights.json)):

| ID | Right | Where | Decisions | Reply within |
|---|---|---|---|---|
| `eu-gdpr-adm` | Human review and explanation of an automated decision (GDPR Arts. 15, 22) | EU/EEA | any | 1 month ⚖️ |
| `eu-ai-act-86` | Explanation of a decision made with a high-risk AI system (AI Act Art. 86) | EU/EEA | credit, jobs, insurance, benefits, education, health | 30 days |
| `eu-dsa-appeal` | Appeal content moderation or an account ban (DSA Arts. 17, 20, 21) | EU/EEA | platforms | 14 days |
| `uk-gdpr-adm` | Human review and explanation of an automated decision (UK GDPR) | UK | any | 1 month ⚖️ |
| `us-ecoa-reasons` | The *specific* reasons for a credit denial (ECOA / Reg B) | US | credit | 30 days ⚖️ |
| `us-fcra-dispute` | A free copy of the report behind a denial, and a dispute (FCRA) | US | credit, jobs, housing, insurance | 30 days ⚖️ |
| `us-ca-ccpa` | The data and automated decision-making used about you (CCPA/CPRA) | California | any | 45 days ⚖️ |
| `us-co-ai-act` | Reasons, data correction and a human appeal (Colorado AI Act) | Colorado | consequential decisions | 30 days |
| `us-nyc-aedt` | Data used by an automated hiring tool, and an alternative process (LL 144) | New York City | employment | 30 days ⚖️ |

⚖️ means the deadline is set by law. Other deadlines are a reasonable period the letter proposes, and are labelled as suggestions everywhere they appear.

State and city users also get the federal rights: `--where us-ca` includes the `us` rights.

## How it works

```mermaid
flowchart LR
    A["Your situation<br/><i>where · what was decided</i>"] --> B{{"rights.json<br/>catalogue"}}
    B -->|match| C["Rights that apply"]
    C --> D["Letter<br/><i>law · asks · reply-by date</i>"]
    D --> E[("Local ledger<br/>~/.appeal/ledger.json")]
    E -->|reply arrives| F["close"]
    E -->|deadline passes| G["Overdue: shows the regulator<br/>to escalate to"]
```

The CLI and the web page read the **same catalogue and the same letter template**, so they cannot drift apart. A browser test confirmed both produce the same letter, byte for byte.

## Quick start

Requires Python 3.9 or newer. Nothing else.

```bash
cd appeal
pip install .            # optional: puts `appeal` on your PATH
python -m appeal --help  # or run it in place, no install
```

### 1. Find your rights

```console
$ appeal rights --where us-co --about employment
us-fcra-dispute              Get and dispute the report behind an adverse decision
                             United States (federal) · reply within 30 days
us-co-ai-act                 Appeal an adverse high-risk AI decision
                             Colorado, US · reply within 30 days (suggested)
```

`appeal show <id>` explains a right in full: when it applies, the law, the response clock, your own time limits, where to escalate, and sources.

### 2. Draft the letter

```bash
appeal letter eu-gdpr-adm \
  --org "Northwind Bank" \
  --decision "declined my loan application using an automated scoring system" \
  --date "2 December 2026" --ref APP-55120 \
  --name "Alex Doe" --contact "alex@example.org" \
  --statement "The decision relied on an income figure of €2,100/month. My actual net income is €4,100/month, as shown in the payslips I submitted." \
  --track -o letter.txt
```

<details>
<summary><b>See the letter it writes</b></summary>

```text
Alex Doe
alex@example.org
16 December 2026

To: Northwind Bank
Re: Request for human review and explanation of an automated decision (GDPR Arts. 15 and 22) | Ref. APP-55120

To whom it may concern,

On 2 December 2026, Northwind Bank declined my loan application using an automated scoring
system. I am writing to exercise my rights under Articles 15 and 22 of the EU General Data
Protection Regulation (GDPR).

Article 22(3) GDPR entitles me to obtain human intervention, to express my point of view and
to contest a decision based solely on automated processing. Article 15(1)(h) entitles me to
meaningful information about the logic involved and the significance and envisaged
consequences of such processing.

My point of view: The decision relied on an income figure of €2,100/month. My actual net
income is €4,100/month, as shown in the payslips I submitted.

I request that you:

1. Have the decision reviewed by a person with the authority and competence to change it,
   taking into account the points I raise in this letter.
2. Provide meaningful information about the logic involved, including the main factors that
   led to this outcome in my case.
3. Provide a copy of the personal data you used to make the decision, and its source
   (Art. 15(1) and 15(1)(g)).
4. Correct any inaccurate personal data you hold about me (Art. 16).

You are required to respond within one month of receipt (Art. 12(3)), extendable by two
further months only if you inform me of the extension and the reasons within the first
month. I therefore expect your full response by 16 January 2027.

If I do not receive an adequate response, I may lodge a complaint with my national data
protection authority (Art. 77 GDPR).

Please confirm receipt of this request.

Sincerely,
Alex Doe
```

Line breaks were added here for reading. The full output is in [`examples/letter-eu-gdpr.txt`](examples/letter-eu-gdpr.txt), with a US credit example in [`examples/letter-us-ecoa.txt`](examples/letter-us-ecoa.txt).
</details>

### 3. Track the reply

```console
$ appeal track
  #  status    due                        organisation           right
  1  waiting   2027-01-16  31d left       Northwind Bank         eu-gdpr-adm
  2  overdue   2026-10-31  46d overdue    Acme Credit            us-ecoa-reasons
     next step: submit a complaint to the Consumer Financial Protection Bureau and your state attorney general.
  3  closed    2026-12-04                 Flick                  eu-dsa-appeal

$ appeal track close 2          # when they reply
$ appeal track --strict         # exits 2 if anything is overdue; works with cron
```

The ledger is a readable JSON file at `~/.appeal/ledger.json`. Set `APPEAL_LEDGER` to keep it somewhere else.

### 4. Share the web version

```bash
appeal page -o appeal.html
```

This writes one self-contained HTML file of about 25 KB, with the whole catalogue built in. It has no external scripts, fonts or trackers, so you can email it, put it on a USB stick or host it on a community site. It works offline, on phones, and in light and dark mode. A ready-built copy is at [`examples/appeal.html`](examples/appeal.html).

## Codebase structure

```
appeal/
├── appeal/
│   ├── __init__.py      version
│   ├── __main__.py      `python -m appeal`
│   ├── cli.py           argparse commands: rights · show · letter · track · page
│   ├── rights.py        loads the catalogue, matches region/domain, calendar-month arithmetic
│   ├── letter.py        Case (the facts you supply) + render() → letter text
│   ├── ledger.py        add / close / status for sent requests (local JSON)
│   ├── page.py          builds the offline HTML by embedding the catalogue
│   └── data/
│       ├── rights.json  ◀ all legal content: rights, citations, clocks, escalation, letter template
│       └── page.html    web UI template (vanilla JS, no build step)
├── tests/
│   └── test_appeal.py   16 tests: catalogue integrity, matching, deadlines, letters, ledger, page, CLI
├── examples/            sample letters + the prebuilt offline page
├── docs/                screenshots
└── pyproject.toml       zero dependencies; installs the `appeal` command
```

**Design principles**

- **Law is data, not code.** Every citation, deadline and escalation path is in `rights.json`. A lawyer or advocate can review or fix the catalogue without reading Python.
- **Same source for every interface.** The CLI and the web page render the same template from the same file. A test fails if the shipped page is out of date.
- **Private by default.** Nothing leaves the device. There is no telemetry, server or account.
- **Honest about certainty.** Deadlines set by law are labelled separately from suggested ones. Rights whose start dates are uncertain (EU AI Act Art. 86, Colorado AI Act) carry a visible note.
- **Small.** About 400 lines of Python and one HTML file. Standard library only.

## Adding a right

Add an object to `rights` in `appeal/data/rights.json`:

```jsonc
{
  "id": "xx-short-name",
  "title": "Short action-oriented title",
  "region": "us",                       // a key from "regions" (add new regions there)
  "domains": ["credit"],                // or ["*"] for any decision
  "when": "Plain-language test for whether this applies.",
  "law": "the Statute Name (citation)", // completes "exercise my rights under …"
  "subject": "Letter subject line",
  "basis": "One paragraph citing what the law entitles the person to.",
  "asks": ["Numbered request 1", "Numbered request 2"],
  "clock": {"n": 30, "unit": "day", "statutory": true, "label": "30 days of receipt (cite)"},
  "escalate": "complain to … .",        // completes "I may …"
  "escalate_link": "https://…",
  "your_deadline": "optional: time limits the person must meet",
  "notes": "optional: caveats such as commencement dates",
  "sources": ["https://primary-source"]
}
```

Then run `python -m appeal page -o examples/appeal.html` and `python -m unittest discover -s tests`. The tests check that every right is complete, uses known regions and domains, links only to `https://` sources, and renders with no leftover placeholders.

Good next additions: Brazil's LGPD Art. 20, Canada's Quebec Law 25, US Medicare Advantage algorithmic denials, and tenant-screening rules in more US states.

## Limits and responsible use

- **This is a drafting aid, not legal advice.** It helps you assert rights you may have. It can't tell you whether an exception applies to your case, for example whether a decision was *solely* automated under GDPR Art. 22.
- **Laws change.** The catalogue was last reviewed in **December 2026** (`"reviewed"` in the data file). Check the linked primary sources, especially for new AI laws whose start dates have moved.
- **Send it in a way you can prove.** Use the organisation's privacy or complaints address, or recorded post, and keep a copy. The deadline usually runs from when they *receive* the request.
- If a lot is at stake (a home, a job, benefits), contact a legal aid organisation, consumer advocate or ombudsman. The letter `appeal` writes is a good starting point to bring to them.

## License

MIT
