<div align="center">

# 🔍 Second Look

**Check a suspicious message before you act on it.**<br>
Second Look explains *which* scam tactics a message uses and *why* they work. It runs offline, and nothing you paste leaves your device.

`zero dependencies` · `~550 lines` · `works offline` · `Python CLI + one-file web app` · `MIT`

<img src="docs/screenshot.png" alt="Second Look flagging a grandparent scam text: strong signs of a scam, with the suspicious phrases highlighted and explained" width="640">

</div>

---

## The problem

Fraud is now one of the most common crimes people run into, and it is growing fast:

- US consumers **reported losing more than $12.5 billion to fraud in 2024**, a sharp jump from the year before ([FTC Consumer Sentinel](https://www.ftc.gov/news-events/data-visualizations)).
- The FBI's Internet Crime Complaint Center logged **$16.6 billion in losses in 2024**, and people **over 60 reported the largest losses of any age group** ([FBI IC3 annual reports](https://www.ic3.gov/AnnualReport/Reports)).
- Only a small share of victims ever report, so the real figures are higher.

Scam messages rarely depend on clever technology. They work on **psychology**: a deadline, a scary authority figure, a request to keep quiet, a payment method that can't be reversed. Once you know the playbook, it is easy to spot. Most people just never see it laid out.

Today's tools mostly fall into two groups:

| Approach | Problem |
|---|---|
| Carrier and email spam filters | Invisible, so they teach you nothing. Whatever slips through looks *more* trustworthy. |
| Cloud "AI scam checkers" | You send your private messages to a third party, and you get a verdict without an explanation. |

## The idea

Second Look is a **second opinion that teaches**. You paste a text, email or what a caller said. It tells you:

1. **How worried to be**: *No common signs* · *Some warning signs* · *Strong signs of a scam*
2. **Exactly which words** triggered each concern, highlighted in your message
3. **Why** that tactic works on people, in plain language
4. **What to do** about it

After a few uses, you start spotting the tactics yourself. That is the real goal.

### Design principles

| Principle | How it shows up |
|---|---|
| 🔒 **Private by design** | Runs 100% locally. There is no server, no analytics, no network calls. The web app works from a USB stick with Wi-Fi off. |
| 🔎 **Explainable** | No black-box model. Every point of the score traces back to one readable rule in [`rules.json`](secondlook/rules.json). |
| 🙅 **Honest about limits** | It never says "safe", only "no *common* signs found", and it always tells you to verify independently. |
| 🎓 **Teaches** | Each flag explains the psychology and the safe action, so you learn more than a pass/fail. |
| ♿ **Accessible** | Large type, high contrast, light and dark themes, keyboard friendly, screen-reader live region, plain wording. |
| 🪶 **Lightweight** | No dependencies, no build step, no install needed. The full rulebook is about 15 KB. |

---

## Quick start

### Web app (for everyone)

Open **`web/index.html`** in any browser. That's it, with no server and no install. Hand it to a parent or grandparent on a USB stick, or host the `web/` folder on any static host.

### Command line (for developers)

```bash
cd second-look
python -m secondlook "Your account will be suspended within 24 hours. Verify at paypa1-secure.com/login"
python -m secondlook -f message.txt       # from a file
pbpaste | python -m secondlook            # from stdin / clipboard
python -m secondlook --json "..."         # machine-readable report
pip install .  &&  secondlook "..."       # optional: install the command
```

```text
[X] STRONG SIGNS OF A SCAM  (score 13)
Do not reply, click, pay, or call any number in this message. ...

Message
  [FINAL NOTICE] from the [IRS]: a [warrant] has been issued for your [arrest].
  Pay [within 24 hours] using Google Play [gift cards]. [Do not tell your bank].

Why
  +3 Asks for gift cards  (Unusual way to pay: "gift cards")
     No real business or agency accepts gift cards as payment. ...
     -> Never pay anyone with gift cards because a message or caller asked you to.
  +3 Tells you to keep it secret  (Asking for secrecy: "Do not tell your bank")
  +2 Artificial deadline  (Rushing you: "FINAL NOTICE", "within 24 hours")
  +2 Threat of arrest or legal action  (Scaring you: "warrant", "arrest")
  +1 Mentions a government agency  (Posing as someone official: "IRS")
  +bonus Scams usually stack several pressure tactics at once. ...
```

### As a library

```python
from secondlook import analyze

report = analyze("Hi Mom, I lost my phone, this is my new number. Can you send $400 by Zelle?")
report["level"]                          # 'high'
[f["title"] for f in report["findings"]] # ["Urgent family emergency", "Contact from a 'new number'", ...]
```

---

## How it works

```mermaid
flowchart LR
    A[Message text] --> B[Normalize<br/>curly quotes → straight]
    B --> C[Tactic rules<br/>22 regex patterns<br/>+ negation guard]
    B --> D[Link inspector<br/>lookalike · punycode · IP<br/>hidden @ · shortener · TLD]
    C --> E[Findings<br/>with evidence spans]
    D --> E
    E --> F{Score<br/>Σ weights<br/>+2 if ≥3 tactics}
    F -->|< 3| G[🟢 No common signs]
    F -->|3–5| H[🟠 Some warning signs]
    F -->|≥ 6| I[🔴 Strong signs of a scam]
```

### 1. Tactic rules

Each rule in [`rules.json`](secondlook/rules.json) is a pattern, a weight (1 to 3), and the human explanation:

```json
{
  "id": "share_code", "category": "credentials", "weight": 3,
  "title": "Asks for a one-time code",
  "pattern": "\\b(?:send|share|give|tell|read|provide|forward|reply with)\\b[^.!?\\n]{0,30}\\b(?:code|pin|passcode|otp)\\b",
  "except": "\\b(?:never|not|don'?t|won'?t|nobody|no one)\\b",
  "why": "A one-time code is the key to your account. Whoever has it can log in as you.",
  "advice": "Never share a code that was sent to you, even with someone claiming to be the company."
}
```

The optional **`except`** guard looks just before each match, so the genuine *"Never share this code with anyone"* is not flagged, while *"please read me the code we sent"* is.

### 2. The ten tactics

| Category | What it catches | Example trigger |
|---|---|---|
| ⏱️ Rushing you | Deadlines, account-lock threats | *"within 24 hours"*, *"account will be suspended"* |
| 🏛️ Posing as someone official | Government, tech support, bank fraud team, couriers | *"IRS"*, *"Microsoft support"*, *"package could not be delivered"* |
| 💳 Unusual way to pay | Gift cards, crypto, wire, P2P apps, fees, overpayment | *"Google Play gift cards"*, *"Bitcoin ATM"*, *"refund the difference"* |
| 🤫 Asking for secrecy | Isolation from family and bank | *"don't tell your bank"*, *"stay on the line"* |
| 🔑 Asking for private details | One-time codes, passwords, identity | *"read me the 6-digit code"* |
| 🎁 Too good to be true | Prizes, guaranteed returns | *"you have won"*, *"earn $500 per day"* |
| 😨 Scaring you | Arrest, lawsuits, "infected" devices | *"warrant for your arrest"*, *"virus detected"* |
| 👵 Emergency from a "loved one" | New-number and grandparent scams | *"Hi Mum, this is my new number"* |
| 🖥️ Wants control of your device | Remote-access apps | *"AnyDesk"*, *"remote session"* |
| 🔗 Suspicious link | Deceptive web addresses | `paypa1-secure.com`, `http://paypal.com@185.22.10.4` |

### 3. Link inspector

[`links.py`](secondlook/links.py) pulls out every URL, including bare ones like `usps-help.top/track`, and checks:

| Check | Catches | Weight |
|---|---|---|
| `link_lookalike` | Brand name in a domain the brand doesn't own (`amaz0n-verify.co`, digit/`rn`→`m` swaps) | 3 |
| `link_punycode` | Look-alike letters from other alphabets (`xn--pypal-…`) | 3 |
| `link_userinfo` | `https://paypal.com@evil.site`, where the real host is after the `@` | 3 |
| `link_ip` | Raw IP addresses instead of names | 2 |
| `link_shortener` | `bit.ly` and similar links that hide the destination | 1 |
| `link_risky_tld` | Throwaway endings like `.top`, `.xyz`, `.zip` | 1 |

Brand matching uses whole tokens, so `purchase.com` doesn't count as a `chase` lookalike and `startups.io` doesn't count as `ups`.

### 4. Scoring

Each rule counts **once**, no matter how often it fires, so repetition can't inflate the score. Real scams **stack** tactics (urgency + authority + odd payment), so three or more distinct categories add a **+2 combination bonus**. The thresholds live in `rules.json` and are easy to tune.

---

## Codebase structure

```text
second-look/
├── README.md               ← you are here
├── LICENSE                 ← MIT
├── pyproject.toml          ← optional `pip install .` → `secondlook` command
│
├── secondlook/             ← Python package (stdlib only)
│   ├── rules.json          ★ THE single source of truth: tactics, weights, wording, link config
│   ├── engine.py           analyze(text) → report: runs rules, collects evidence, scores
│   ├── links.py            URL extraction + 6 deception checks (no URL library needed)
│   ├── __main__.py         CLI: colored, highlighted, explained output, or --json
│   └── __init__.py         public API: analyze, load_rules
│
├── web/                    ← open index.html directly, no server or build
│   ├── index.html          accessible single-page UI (inline CSS + ~80 lines of JS)
│   ├── engine.js           line-for-line port of engine.py + links.py
│   └── rules.js            GENERATED copy of rules.json (lets the app run from file://)
│
├── scripts/
│   └── sync_rules.py       regenerates web/rules.js after you edit rules.json
│
├── tests/
│   ├── cases.json          ★ shared golden cases: scams AND genuine messages
│   ├── test_engine.py      Python: cases, link checks, rules.js freshness
│   └── engine.test.mjs     Node: the same cases against the JS engine (parity)
│
└── docs/
    └── screenshot.png
```

### Data flow

```mermaid
flowchart TB
    R[(rules.json)] -->|load_rules| PY[engine.py + links.py]
    R -->|sync_rules.py| RJ[web/rules.js]
    RJ --> JS[web/engine.js]
    PY --> CLI[CLI / library]
    JS --> UI[web/index.html]
    T[(tests/cases.json)] -.->|must agree| PY
    T -.->|must agree| JS
```

**Why two engines?** The Python engine serves developers, scripting and integrations. The JS engine lets non-technical people use the tool with nothing installed. Both read one rulebook, and one shared test file checks that they give **identical** verdicts, so they can't drift apart without a failing test.

### Report shape (both engines)

```jsonc
{
  "level": "high",                       // low | caution | high
  "score": 11,
  "verdict": { "title": "...", "message": "..." },
  "combo": "Scams usually stack ...",    // or null
  "categories": ["family", "payment", "secrecy"],
  "findings": [{
    "id": "secrecy", "category": "secrecy", "category_label": "Asking for secrecy",
    "title": "...", "weight": 3, "why": "...", "advice": "...",
    "evidence": [{ "text": "don't tell Mom", "start": 120, "end": 134 }]
  }]
}
```

---

## Development

```bash
python -m unittest discover tests          # Python engine
node --test tests/engine.test.mjs          # JS engine (same cases)
python scripts/sync_rules.py               # after editing rules.json
```

**Adding a rule** takes four steps:

1. Add an entry to `secondlook/rules.json` (keep the regex portable: no lookbehind, no inline flags).
2. Add at least one scam case **and one genuine message** that must *not* trigger it to `tests/cases.json`.
3. Run `python scripts/sync_rules.py`.
4. Run both test suites.

## Limitations

Read these before you rely on it:

- **English only**, tuned to common US/UK/Commonwealth scam scripts.
- **Pattern-based.** A new or carefully worded scam can score "low". That is why the low verdict never says "safe".
- **It does not check links online** (by design, for privacy). It can't know whether a domain is newly registered or already on a blocklist.
- **False positives happen**, for example a real bank alert that mentions "suspicious activity". The explanation lets *you* judge, and genuine alerts usually score low.
- It is a **teaching aid and a speed bump**, not a replacement for your bank's fraud line.

## Roadmap ideas

- Translations of `rules.json` (Spanish, Hindi, Tagalog, and others), since the rule format is language-agnostic
- Installable PWA and share-sheet target ("Share → Second Look" from the messages app)
- Opt-in, privacy-preserving community rule contributions
- Optional local small-language-model "second opinion" that stays **subordinate** to the explainable rules

## If you've been targeted

- **Stop contact** and don't send anything more.
- **Call your bank** on the number printed on your card if money or card details are involved.
- **Report it.** In the US: [reportfraud.ftc.gov](https://reportfraud.ftc.gov) and [ic3.gov](https://www.ic3.gov). In the UK: forward scam texts to **7726** and report to Action Fraud. Elsewhere, contact your national consumer-protection agency.
- **Talk to someone.** Scams are designed to fool smart people, and there's no shame in it.

---

<div align="center"><sub>Part of <a href="../README.md">EthicalAI</a>: projects using technology for people-first goals. MIT licensed.</sub></div>
