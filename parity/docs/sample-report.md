# Bias audit report

_3,000 decisions · 1,008 selected (33.6%) · generated 2026-12-08_

**Adverse impact detected for 5 groups (5 statistically significant).**

## sex

42 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Nonbinary | 65 | 38.5% (27.6%–50.6%) | 1.00 | — | 84.0% | 10.0% | reference |
| Male | 1,441 | 34.6% (32.2%–37.1%) | 0.90 | 0.526 | 69.6% | 8.3% | ok |
| Female | 1,452 | 31.8% (29.5%–34.3%) | 0.83 | 0.262 | 60.5% | 5.9% | ok |

## race

43 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Asian | 342 | 37.1% (32.2%–42.4%) | 1.00 | — | 67.6% | 7.0% | reference |
| Hispanic | 485 | 34.4% (30.3%–38.8%) | 0.93 | 0.424 | 64.0% | 6.4% | ok |
| Two or more | 89 | 33.7% (24.7%–44.0%) | 0.91 | 0.550 | 60.0% | 6.8% | ok |
| Black | 497 | 33.6% (29.6%–37.9%) | 0.90 | 0.292 | 63.9% | 5.8% | ok |
| White | 1,544 | 32.5% (30.2%–34.9%) | 0.88 | 0.101 | 66.4% | 7.8% | ok |

## age_band

51 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| 18-34 | 1,223 | 36.5% (33.8%–39.2%) | 1.00 | — | 69.1% | 8.2% | reference |
| 35-54 | 1,316 | 35.7% (33.2%–38.3%) | 0.98 | 0.693 | 68.2% | 8.3% | ok |
| 55+ | 410 | 18.3% (14.9%–22.3%) | 0.50 | <0.001 * | 42.4% | 0.8% | ADVERSE |

## sex × race

85 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Nonbinary × Asian | 6 | 66.7% (30.0%–90.3%) | 1.80 | 0.203 | 100.0% | 0.0% | excluded (<min share) |
| Female × Two or more | 41 | 39.0% (25.7%–54.3%) | 1.05 | 0.820 | 58.3% | 11.8% | excluded (<min share) |
| Nonbinary × Black | 13 | 38.5% (17.7%–64.5%) | 1.04 | 1.000 | 100.0% | 11.1% | excluded (<min share) |
| Male × Asian | 151 | 37.1% (29.8%–45.0%) | 1.00 | — | 73.1% | 8.3% | reference |
| Female × Asian | 183 | 36.1% (29.5%–43.2%) | 0.97 | 0.847 | 62.2% | 5.9% | ok |
| Nonbinary × White | 31 | 35.5% (21.1%–53.1%) | 0.96 | 0.866 | 80.0% | 14.3% | excluded (<min share) |
| Female × Hispanic | 240 | 35.0% (29.2%–41.2%) | 0.94 | 0.675 | 61.6% | 6.1% | ok |
| Male × White | 759 | 34.7% (31.4%–38.1%) | 0.93 | 0.567 | 72.2% | 8.9% | ok |
| Male × Black | 239 | 34.3% (28.6%–40.5%) | 0.93 | 0.576 | 64.3% | 7.9% | ok |
| Nonbinary × Hispanic | 12 | 33.3% (13.8%–60.9%) | 0.90 | 1.000 | 66.7% | 0.0% | excluded (<min share) |
| Nonbinary × Two or more | 3 | 33.3% (6.1%–79.2%) | 0.90 | 1.000 | 100.0% | 0.0% | excluded (<min share) |
| Male × Hispanic | 224 | 33.0% (27.2%–39.4%) | 0.89 | 0.419 | 66.7% | 6.4% | ok |
| Female × Black | 239 | 31.4% (25.8%–37.5%) | 0.85 | 0.245 | 60.7% | 3.3% | ok |
| Female × White | 730 | 29.7% (26.5%–33.1%) | 0.80 | 0.075 | 59.9% | 6.5% | ok |
| Male × Two or more | 44 | 29.5% (18.2%–44.2%) | 0.80 | 0.357 | 60.0% | 4.2% | excluded (<min share) |

## sex × age_band

93 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Nonbinary × 35-54 | 26 | 50.0% (32.1%–67.9%) | 1.30 | 0.243 | 83.3% | 21.4% | excluded (<min share) |
| Male × 18-34 | 591 | 38.6% (34.7%–42.6%) | 1.00 | — | 72.9% | 9.1% | reference |
| Male × 35-54 | 612 | 35.5% (31.8%–39.3%) | 0.92 | 0.262 | 70.6% | 10.4% | ok |
| Nonbinary × 18-34 | 23 | 34.8% (18.8%–55.1%) | 0.90 | 0.713 | 88.9% | 0.0% | excluded (<min share) |
| Female × 35-54 | 653 | 34.5% (30.9%–38.2%) | 0.89 | 0.131 | 64.9% | 5.4% | ok |
| Female × 18-34 | 594 | 34.3% (30.6%–38.3%) | 0.89 | 0.130 | 64.9% | 7.9% | ok |
| Nonbinary × 55+ | 13 | 23.1% (8.2%–50.3%) | 0.60 | 0.388 | 75.0% | 0.0% | excluded (<min share) |
| Male × 55+ | 213 | 21.6% (16.6%–27.6%) | 0.56 | <0.001 * | 53.7% | 1.5% | ADVERSE |
| Female × 55+ | 182 | 13.7% (9.5%–19.5%) | 0.36 | <0.001 * | 29.4% | 0.0% | ADVERSE |

## race × age_band

93 records had an unknown category and are not included below.

| Group | n | Selection rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|---|---|---|---|---|---|---|
| Two or more × 18-34 | 27 | 44.4% (27.6%–62.7%) | 1.05 | 0.831 | 66.7% | 16.7% | excluded (<min share) |
| Asian × 35-54 | 135 | 42.2% (34.2%–50.7%) | 1.00 | — | 71.4% | 10.8% | reference |
| Asian × 18-34 | 145 | 39.3% (31.7%–47.4%) | 0.93 | 0.620 | 73.6% | 5.5% | ok |
| Hispanic × 18-34 | 204 | 37.7% (31.4%–44.6%) | 0.89 | 0.409 | 69.2% | 5.0% | ok |
| Black × 35-54 | 213 | 36.2% (30.0%–42.8%) | 0.86 | 0.257 | 67.6% | 7.2% | ok |
| White × 18-34 | 625 | 35.7% (32.0%–39.5%) | 0.85 | 0.153 | 70.7% | 9.7% | ok |
| White × 35-54 | 681 | 34.8% (31.3%–38.5%) | 0.82 | 0.101 | 69.4% | 8.1% | ok |
| Hispanic × 35-54 | 219 | 34.7% (28.7%–41.2%) | 0.82 | 0.156 | 64.4% | 9.3% | ok |
| Black × 18-34 | 206 | 34.5% (28.3%–41.2%) | 0.82 | 0.148 | 64.0% | 6.6% | ok |
| Two or more × 35-54 | 47 | 31.9% (20.4%–46.2%) | 0.76 | 0.213 | 58.3% | 4.3% | excluded (<min share) |
| Black × 55+ | 69 | 24.6% (16.0%–36.0%) | 0.58 | 0.013 * | 50.0% | 0.0% | ADVERSE |
| Hispanic × 55+ | 57 | 22.8% (13.8%–35.2%) | 0.54 | 0.011 * | 46.4% | 0.0% | excluded (<min share) |
| Two or more × 55+ | 14 | 21.4% (7.6%–47.6%) | 0.51 | 0.131 | 50.0% | 0.0% | excluded (<min share) |
| Asian × 55+ | 55 | 18.2% (10.2%–30.3%) | 0.43 | 0.002 * | 41.7% | 0.0% | excluded (<min share) |
| White × 55+ | 210 | 15.2% (11.0%–20.7%) | 0.36 | <0.001 * | 37.5% | 1.5% | ADVERSE |

---

**Method.** Selection rate = selected ÷ total per group. Impact ratio = group rate ÷ the highest
group rate (the reference). Ratios below the threshold (default 0.80, the EEOC four-fifths rule) are
flagged as adverse impact. p-values compare each group with the reference using a two-proportion
z-test, or Fisher's exact test when expected counts are small; `*` marks p < alpha. Groups below the
minimum share of records are shown but not flagged. TPR / FPR (when labels are given) show whether the
system's errors fall unequally across groups.

**Limitations.** An audit describes outcomes; it does not prove or rule out discrimination. Small
samples, proxy variables, and historical bias in the ground-truth labels all need human judgement.