# Accessibility report

| Page | Score | Errors | Warnings |
|---|---:|---:|---:|
| `examples/before.html` | 0 | 14 | 6 |
| `examples/after.html` | 100 | 0 | 0 |

## `examples/before.html`

| Line | Severity | Rule | WCAG | Problem | Fix |
|---:|---|---|---|---|---|
| 2 | error | `html-lang` | 3.1.1 | No lang attribute, so speech synthesis guesses the language. | <html lang="en"> (or the page's actual language code). |
| 2 | error | `page-title` | 2.4.2 | Missing or empty <title>; it's the first thing announced. | Add a <title> naming the page, then the site: <title>Apply for benefits – City of Example</title>. |
| 5 | error | `zoom-blocked` | 1.4.4 | The viewport stops people zooming in. | Remove user-scalable=no and maximum-scale: content="width=device-width, initial-scale=1". |
| 13 | warning | `page-h1` | 1.3.1 | No <h1>, so there's no quick way to jump to the main content's title. | Give the page one <h1> that names its purpose. |
| 14 | error | `contrast` | 1.4.3 | #ffffff on #f6c945 is 1.57:1; body text needs 4.5:1. | Darken the text or lighten the background. e.g. color: #575757 (4.6:1). |
| 15 | error | `img-alt` | 1.1.1 | Image has no alt attribute, so screen readers announce the file name or nothing. | Describe what the image conveys: alt="Team photo at the 2025 food drive". Use alt="" only if it is purely decorative. |
| 17 | error | `contrast` | 1.4.3 | #a0a0a0 on #ffffff is 2.61:1; body text needs 4.5:1. | Darken the text or lighten the background. e.g. color: #767676 (4.5:1). |
| 18 | warning | `alt-quality` | 1.1.1 | Alt text starts with "image of"; screen readers already say "image". | Drop the prefix: alt="A family at home". |
| 21 | error | `form-label` | 4.1.2 | Field has no programmatic label. A placeholder is not a label: it vanishes as soon as people type. | Add <label for="field-id">…</label> (give the field that id), or wrap the field in a <label>. |
| 22 | error | `form-label` | 4.1.2 | Field has no programmatic label. A placeholder is not a label: it vanishes as soon as people type. | Add <label for="field-id">…</label> (give the field that id), or wrap the field in a <label>. |
| 23 | error | `form-label` | 4.1.2 | Field has no programmatic label. | Add <label for="field-id">…</label> (give the field that id), or wrap the field in a <label>. |
| 24 | error | `contrast` | 1.4.3 | #ffffff on #4caf50 is 2.78:1; body text needs 4.5:1. | Darken the text or lighten the background. e.g. color: #333333 (4.5:1). |
| 24 | warning | `click-div` | 2.1.1 | <div onclick> can be clicked with a mouse but not reached with Tab or Enter. | Use a real <button> (or <a href>) instead; you get keyboard support for free. |
| 27 | warning | `heading-order` | 1.3.1 | Jumps from <h3> to <h5>; the outline looks like content is missing. | Use <h4> here, and style it with CSS if it needs to look smaller. |
| 28 | warning | `link-purpose` | 2.4.4 | "click here" makes no sense when links are read as a list. | Say where it goes: "Read the 2026 annual report" instead of "click here". |
| 29 | error | `control-name` | 4.1.2 | Link has no text, so it's announced only as "link". | Add visible text, or aria-label="…" for icon-only controls. |
| 30 | error | `control-name` | 4.1.2 | Button has no text, so it's announced only as "button". | Add visible text, or aria-label="…" for icon-only controls. |
| 30 | warning | `tabindex` | 2.4.3 | tabindex="3" pulls this ahead of the natural reading order. | Use tabindex="0" (or none) and order the DOM the way it should be read. |
| 31 | error | `frame-title` | 4.1.2 | Embedded frame has no title, so its content is unidentified. | Add title="…" describing it, e.g. title="Map of the clinic location". |
| 32 | error | `autoplay` | 1.4.2 | Plays sound automatically with no guaranteed way to stop it first. | Remove autoplay, or add muted and visible controls. |
