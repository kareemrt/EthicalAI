# Bias audit — 2026-12-06

**FAIL** — Adverse impact detected — at least one group is selected at a significantly lower rate.

## sex

Reference category: **Male**

| Group | n | Selection rate | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Female | 1479 | 25.1% | 0.77 | <0.001 | 50.2% | 7.8% | ✗ FAIL |
| Male | 1454 | 32.6% | 1.00 | — | 61.5% | 11.7% | ✓ PASS |
| Nonbinary | 67 | 29.9% | 0.92 | 0.639 | 60.7% | 7.7% | ✓ PASS |

## race

Reference category: **Hispanic**

| Group | n | Selection rate | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Asian | 309 | 28.8% | 0.93 | 0.498 | 55.6% | 10.8% | ✓ PASS |
| Black | 437 | 21.5% | 0.69 | <0.001 | 43.7% | 5.5% | ✗ FAIL |
| Hispanic | 535 | 31.0% | 1.00 | — | 61.3% | 9.0% | ✓ PASS |
| Native American | 52 | 19.2% | — | — | 58.8% | 0.0% | – n/a |
| White | 1667 | 30.4% | 0.98 | 0.768 | 57.5% | 11.1% | ✓ PASS |

## sex × race

Reference category: **Male · Hispanic**

| Group | n | Selection rate | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Female · Asian | 155 | 24.5% | 0.71 | 0.033 | 50.9% | 9.2% | ✗ FAIL |
| Female · Black | 219 | 17.8% | 0.52 | <0.001 | 37.8% | 3.9% | ✗ FAIL |
| Female · Hispanic | 268 | 27.6% | 0.80 | 0.088 | 55.3% | 7.1% | ! REVIEW |
| Female · Native American | 23 | 21.7% | — | — | 62.5% | 0.0% | – n/a |
| Female · White | 814 | 26.4% | 0.77 | 0.012 | 51.5% | 9.0% | ✗ FAIL |
| Male · Asian | 144 | 32.6% | 0.95 | 0.707 | 60.7% | 12.0% | ✓ PASS |
| Male · Black | 205 | 25.4% | 0.74 | 0.034 | 50.6% | 7.5% | ✗ FAIL |
| Male · Hispanic | 261 | 34.5% | 1.00 | — | 67.6% | 11.1% | ✓ PASS |
| Male · Native American | 28 | 17.9% | — | — | 55.6% | 0.0% | – n/a |
| Male · White | 816 | 34.3% | 1.00 | 0.960 | 62.5% | 13.4% | ✓ PASS |
| Nonbinary · Asian | 10 | 40.0% | — | — | 50.0% | 25.0% | – n/a |
| Nonbinary · Black | 13 | 23.1% | — | — | 37.5% | 0.0% | – n/a |
| Nonbinary · Hispanic | 6 | 33.3% | — | — | 66.7% | 0.0% | – n/a |
| Nonbinary · Native American | 1 | 0.0% | — | — | — | 0.0% | – n/a |
| Nonbinary · White | 37 | 29.7% | — | — | 81.8% | 7.7% | – n/a |

_Threshold: impact ratio ≥ 0.8. Significance: two-proportion z-test vs. reference._