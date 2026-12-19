<div align="center">

# ramp

**Find the accessibility barriers in your HTML before your users hit them.**

A zero-dependency WCAG 2.2 auditor for HTML files, folders and URLs.
Every finding names the success criterion, the people it shuts out, and a concrete fix.

`python ≥ 3.9` · `0 dependencies` · `17 rules` · `text / JSON / Markdown / HTML` · `CI-ready exit codes`

<img src="docs/terminal.png" alt="Terminal output of ramp: before.html scores 0/100 with errors for missing language, missing title, blocked zoom, missing h1 and low contrast, each with a fix; after.html scores 100/100." width="820">

</div>

---

## Why this exists

About **1.3 billion people**, one in six worldwide, live with a significant disability (WHO, 2023).
For many of them the web is the only way to apply for benefits, book a doctor, or pay rent, and
most of it is still broken for them. The 2025 [WebAIM Million](https://webaim.org/projects/million/2025)
scan of the top one million home pages found:

| Barrier (WCAG failure) | Share of home pages | ramp rule |
|---|---:|---|
| Low-contrast text | **79.1%** | `contrast` |
| Images without alt text | **55.5%** | `img-alt` |
| Form fields without labels | **48.2%** | `form-label` |
| Empty links | **45.4%** | `control-name` |
| Empty buttons | **29.6%** | `control-name` |

These are not subtle problems. They are mechanical, detectable in the markup, and cheap to fix,
but only if someone notices them before the page ships. Accessibility is also now law with
deadlines: the **European Accessibility Act** has applied since 28 June 2025, and the US DOJ's
**ADA Title II rule** requires WCAG 2.1 AA for large state and local government sites from April 2026.

Existing tools mostly need a headless browser, Node, or a SaaS account. That's fine for big
teams and a real obstacle for the small nonprofit, the city clerk's office, or the student who
built the food-bank sign-up page. **ramp is one `pip install` (or none: copy the folder) and runs anywhere Python does.**

## What it does

<img src="docs/how-it-works.svg" alt="Pipeline: Load (files, folders, URLs) → Parse (tree, accessible names, CSS colour cascade) → Check (17 WCAG rules) → Report (score, four formats, CI exit code)." width="100%">

- **Explains, not just flags.** Each finding says what's wrong in plain language, who it affects,
  and how to fix it, down to a passing colour for contrast failures (`e.g. color: #767676 (4.5:1)`).
- **Low noise.** Rules report only what static HTML can prove. Background images, CSS variables and
  semi-transparent colours are skipped instead of guessed. Pages known to be accessible
  (W3C WAI, GOV.UK) scan clean.
- **Private by design.** Runs locally. Nothing is uploaded; URLs are fetched only when you pass one.
- **Built for CI.** Exits `1` when errors are found, so an inaccessible page blocks the pull request
  the same way a failing test does.

## Quick start

```bash
pip install ./ramp          # or skip installing and use: python -m ramp
ramp site/                  # every .html file under site/
ramp index.html https://example.org/apply
ramp site/ -f html -o a11y-report.html   # shareable report
```

```bash
ramp --rules                # list every rule
ramp site/ --only contrast,form-label
ramp site/ --fail-on warning --min-score 90
```

| Option | Meaning |
|---|---|
| `-f, --format` | `text` (default), `json`, `md`, `html` |
| `-o, --output` | write the report to a file |
| `--fail-on` | `error` (default), `warning`, or `never` |
| `--min-score N` | also fail if any page scores below N |
| `--only / --skip` | comma-separated rule ids |

**Exit codes:** `0` clean · `1` findings at the `--fail-on` level, score below `--min-score`, or a target that couldn't be read · `2` nothing to scan.

### As a library

```python
from ramp import scan, scan_html

page = scan_html(open("index.html").read(), "index.html")
print(page.score, page.errors)
for f in page.findings:
    print(f.line, f.rule, f.wcag, f.message, f.fix)
```

## The HTML report

A single self-contained file you can attach to a ticket or send to whoever owns the site.
Worst pages first, with a summary of which barriers recur. Follows the reader's light or dark
setting, and passes its own audit.

<table><tr>
<td><img src="docs/report-light.png" alt="HTML report in light mode: after.html scores 100, before.html scores 0 with chips summarising each barrier type and detailed findings below." width="420"></td>
<td><img src="docs/report-dark.png" alt="The same HTML report in dark mode." width="420"></td>
</tr></table>

Sample outputs for the example pages: [`report.html`](examples/report.html) ·
[`report.md`](examples/report.md) · [`report.json`](examples/report.json)

## Rules

| Rule | Level | WCAG 2.2 | Catches | Who it blocks |
|---|---|---|---|---|
| `img-alt` | error | 1.1.1 A | `<img>`, `<area>`, image buttons with no alt | Screen-reader users |
| `alt-quality` | warning | 1.1.1 A | alt that is a filename, `"image"`, or starts "picture of…" | Screen-reader users |
| `svg-name` | warning | 1.1.1 A | `role="img"` SVG with no name | Screen-reader users |
| `form-label` | error | 4.1.2 A | inputs, selects, textareas with no label (placeholders don't count) | Screen-reader and voice-control users |
| `control-name` | error | 4.1.2 A | icon-only links and buttons with no accessible name | Screen-reader users |
| `link-purpose` | warning | 2.4.4 A | "click here", "read more", "learn more" | People navigating by a list of links |
| `heading-order` | warning | 1.3.1 A | `<h2>` → `<h4>` style jumps | Screen-reader users |
| `page-h1` | warning | 1.3.1 A | no main heading | Screen-reader users |
| `html-lang` | error | 3.1.1 A | missing `<html lang>` | Screen-reader users (wrong voice) |
| `page-title` | error | 2.4.2 A | missing or empty `<title>` | Screen-reader users, anyone with many tabs |
| `frame-title` | error | 4.1.2 A | `<iframe>` with no title | Screen-reader users |
| `contrast` | error | 1.4.3 AA | text below 4.5:1 (3:1 for large text), from inline styles and `<style>` rules | Low-vision and older readers |
| `zoom-blocked` | error | 1.4.4 AA | `user-scalable=no`, `maximum-scale` < 2 | Low-vision people who zoom |
| `autoplay` | error | 1.4.2 A | `<video>` / `<audio>` autoplaying unmuted | Screen-reader users, sensory sensitivities |
| `tabindex` | warning | 2.4.3 A | `tabindex` > 0 | Keyboard and switch users |
| `meta-refresh` | error | 2.2.1 A | timed refresh or redirect | Slow readers, screen-reader users |
| `click-div` | warning | 2.1.1 A | `<div onclick>` with no role or tabindex | Keyboard, switch and voice users |

**Score.** Each page starts at 100. Every distinct failing rule costs 12 points (error) or 5
(warning), and repeats of the same rule cost a quarter of that each, capped at eight repeats, so
one broken template doesn't swamp everything else. The score is a trend line for a team, not a
compliance certificate.

## Use it in CI

```yaml
# .github/workflows/a11y.yml
name: accessibility
on: [pull_request]
jobs:
  ramp:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install ./ramp
      - run: ramp public/ -f md -o a11y.md || (cat a11y.md >> "$GITHUB_STEP_SUMMARY"; exit 1)
```

## Codebase

```
ramp/
├── ramp/
│   ├── __init__.py      public API: scan(), scan_html(), PageResult
│   ├── __main__.py      enables `python -m ramp`
│   ├── cli.py           argument parsing, output routing, exit codes
│   ├── scan.py          loads files / folders / URLs, runs rules, computes the score
│   ├── dom.py           forgiving HTML tree on html.parser: line numbers, visible text, hidden checks
│   ├── color.py         colour parsing, WCAG luminance + contrast, a small CSS cascade
│   ├── rules.py         the 17 rules, accessible-name logic, Finding dataclass
│   └── report.py        text, JSON, Markdown and self-contained HTML renderers
├── examples/
│   ├── before.html      a realistic benefits-application page with common barriers
│   ├── after.html       the same page, fixed (scores 100)
│   └── report.*         generated sample reports
├── tests/test_ramp.py   unittest suite, no dependencies
├── docs/                README images
└── pyproject.toml
```

**Data flow:** `cli.main` → `scan.scan` expands targets → `dom.parse` builds a `Node` tree →
`rules.run` builds a `Ctx` (id index, `<label for>` set, `color.Cascade`) and calls every rule →
each rule yields `(node, message, fix)` → wrapped in a `Finding` → `report.FORMATS[fmt]` renders.

**Adding a rule** is one decorated function in `rules.py`:

```python
@rule("lang-valid", "error", "3.1.1", "Language code is invalid", "Screen-reader users")
def lang_valid(ctx):
    for n in ctx.root.iter("html"):
        if n.get("lang") == "english":
            yield n, 'lang="english" is not a language code.', 'Use lang="en".'
```

Then add a positive and a negative case to `tests/test_ramp.py`.

## Tests

```bash
python -m unittest discover -s tests     # 15 tests, runs in well under a second
```

Covers colour maths against WCAG reference values, every rule with passing and failing markup,
hidden-content handling, the example pages end to end, all output formats, and CLI exit codes.

## Limits, honestly

Automated checks catch only a minority of real accessibility problems. ramp reads markup; it
doesn't run JavaScript, compute layout, or listen to a screen reader. It can't tell whether alt
text is *accurate*, whether focus is visible, whether a custom widget works with a keyboard, or
whether content makes sense. A clean ramp report means "no detectable barriers": the next step
is always to unplug the mouse, try the page with a keyboard, and try it with a screen reader
(VoiceOver, NVDA or TalkBack are free). Better still, pay disabled people to test it.

Contrast checking resolves inline styles and simple `tag`, `.class`, `#id` and `tag.class`
selectors. Pages styled entirely by external stylesheets or CSS variables get structure checks
only, and contrast is silently skipped rather than guessed.

## License

MIT
