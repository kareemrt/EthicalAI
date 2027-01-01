# The rules, and where they come from

The rules live in [`src/rules.js`](../src/rules.js), and each row below has a test in
[`test/rules.test.js`](../test/rules.test.js). Sources were read in January 2027. Guidance changes, and
local orders win, so have a clinician compare this page with your own protocol before you rely on the tool.

## Who needs what

The first matching row applies. Windows run from the **first** exposure.

| Contact | Treatment | Window | Call priority |
|---|---|---|---|
| Severely immunocompromised, whatever their vaccination record | IG by drip, 400 mg/kg | 6 days | High risk |
| Lab-confirmed immunity | None | – | – |
| Enough documented doses (see below) | None | – | – |
| Born before 1957, not a health worker | None | – | – |
| Under 6 months | IG injection, 0.5 mL/kg | 6 days | High risk |
| Needs two doses and has one | Second MMR dose, 28 days after the first | 72 hours | One dose |
| Pregnant, no proof of immunity | IG by drip | 6 days | High risk |
| Cannot have MMR | IG: injection under 30 kg, drip from 30 kg | 6 days | High risk |
| 6 to 11 months | MMR, or IG injection | 72 hours, or 6 days | High risk |
| Everyone else with no proof of immunity | MMR | 72 hours | Unprotected |

- **Enough doses** means two for ages 5 to 18 and for health workers, and one for everyone else.
  Doses before the first birthday do not count.
- **One dose, but cannot have another now** (pregnant, MMR not allowed, or a dose in the last few weeks): no urgent
  treatment. One dose is enough to rule out needing IG.
- **IG injections** stop at 15 mL.
- **Watch for symptoms** for 21 days after the **last** exposure, or 28 days if IG may be given.
- **Health workers** without proof of immunity stay off work from day 5 after the first exposure to day 21 after the last.
- **A case is infectious** from 4 days before the rash to 4 days after. Exposures outside that are flagged for checking.

## Choices made here

Where guidance leaves room, the tool picks one reading:

- "Within six days" is read as 144 hours, the stricter reading.
- A blank dose count means no proof. CDC treats people without documents as susceptible.
- Health workers born before 1957 are offered MMR, as recommended during outbreaks.
- A healthy person over 12 months who misses the 72 hours is shown as "window shut". IG is still possible for
  some of them, mainly after close household or classroom contact, and the page says to ask a clinician.
- Adults who need two doses for other reasons (students, travellers, people living with someone
  immunocompromised) are **not** detected. Check them by hand.
- Someone already on regular IVIG may not need more. The tool does not ask about this.

## Sources

- CDC, [Immune globulin for measles post-exposure prophylaxis](https://www.cdc.gov/measles/downloads/measles-immune-globulin-post-exposure-prophylaxis.pdf)
- CDC, [Surveillance manual, chapter 7: Measles](https://www.cdc.gov/surv-manual/php/table-of-contents/chapter-7-measles.html)
- Michigan DHHS, [Use of vaccine and immune globulin](https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Adult-and-Childrens-Services/PDFs/MDHHS_Use-of-Vaccine-and-IG_November-2026_V2.pdf), November 2026
