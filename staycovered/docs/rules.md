# The rules, and where each one comes from

Checked on January 2, 2027. The main source is the interim final rule,
[91 FR, June 3, 2026, CMS-2454-IFC](https://www.govinfo.gov/content/pkg/FR-2026-06-03/html/2026-11094.htm).
Section numbers are in 42 CFR.

## Ways a month can count (`src/rules.js`)

| Rule in the code | Section | Detail |
|---|---|---|
| 80 hours of work, community service or a work program | 435.552(a)(1) to (3) | Work includes unpaid and in-kind work |
| School at least half-time | 435.552(a)(4) | The school decides what half-time is. Its hours are not added to other hours |
| A mix adding up to 80 hours | 435.552(a)(5), (e) | Includes school below half-time |
| Credit hours × 3 × 4.33 | 435.552(d) | 4 credits is 51.96 hours a month |
| Income of $580 or more | 435.552(a)(6), (f) | 80 × the federal minimum wage of $7.25. Household income, counted the way Medicaid counts it (MAGI) |
| Seasonal work averaging $580 | 435.552(a)(7), (g) | Average of the 6 months before the month being checked |
| Low income turned into hours | 435.552(e)(2) | State option, and only when hours are not documented |
| Exempt for part of the month | 435.553(a)(4) | |
| In jail or prison, then or in the 3 months before | 435.553(b), 435.554(c)(9) | |
| Hospital stay, medical travel, declared disaster | 435.555(d) | State option |

## People the rule does not apply to

| Exemption | Section |
|---|---|
| Under 19, 65 or older, on Medicare, or covered by another Medicaid group | 435.551 |
| Former foster youth under 26 | 435.554(c)(1) |
| American Indian or Alaska Native | 435.554(c)(2) |
| Parent, guardian or caregiver of a child 13 or younger or a disabled person | 435.554(c)(3) |
| Veteran rated 100% disabled | 435.554(c)(4) |
| Medically frail or special medical needs | 435.554(c)(5) |
| Meeting TANF work rules | 435.554(c)(6) |
| In a SNAP household and subject to SNAP work rules | 435.554(c)(7) |
| In drug or alcohol treatment | 435.554(c)(8) |
| Pregnant or postpartum | 435.554(c)(10) |

**SNAP.** The rule's preamble says states only need to confirm that a person is subject to SNAP work rules, not that they are
meeting them.

**Serious health conditions.** The rule also required that the condition "significantly impairs" a person's ability to comply.
A federal court [struck that part down on October 29, 2026](https://www.alston.com/en/insights/publications/2026/12/medicaid-work-requirement-update),
and CMS [appealed in December](https://www.beckershospitalreview.com/finance/cms-appeals-medically-frail-ruling-on-medicaid-work-requirements-5-things-to-know/).
The page does not require it, but suggests the doctor's note mention any limits. People in stable recovery from a
substance use disorder for 5 years or more do not count under that category.

## Which months, and by when (`src/plan.js`)

| Rule in the code | Section | Choice made |
|---|---|---|
| Applying: the 1 to 3 months just before | 435.556(a)(1) | Every one must count |
| Renewing: 1 or more months since the last approval | 435.556(a)(2) | Any of them, in any order. The renewal month is included, following CMS's July to December example |
| 30 days to reply, starting when the notice is received | 435.558(a)(2) | The day of receipt is day 1 |
| A notice is received 5 days after its date | 435.558(c)(4) | So the last day is the notice date plus 34 days |
| States must check their own records first | 435.557(b), (c) | Quoted on the proof sheet |
| States must accept other information when no document exists | 435.557(b)(2)(iii) | The "No paper exists" box. Health exemptions follow separate rules in 435.557(f) |
| No waiting period to apply again | 435.558(e) | |

Some states use a different method to average changing income. Where they do, a seasonal worker may qualify even when this
page says they fall short.

## What each state is doing (`src/states.js`)

From [HFMA](https://www.hfma.org/payment-reimbursement-and-managed-care/medicaid-work-requirements-state-decisions-2027/),
[Medicaid Monitor](https://medicaidmonitor.org/analysis/data-briefs/work-requirement-hold-harmless-2026-12-11) and
[KFF](https://www.kff.org/medicaid/medicaid-work-requirements-tracker-overview/), December 2026.
Thirty states and DC chose not to end coverage over this rule before July 2027. Kentucky and Nevada have open questions,
which the page mentions.

## Keeping this current

1. Update the value in `src/`, and its row here.
2. Change `AS_OF` in `src/states.js`.
3. Run `node --test`.

Watch for the appeal, a final rule, and July 1, 2027, when most states may start ending coverage.
