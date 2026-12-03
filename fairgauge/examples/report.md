# Bias audit — **FAIL**

2500 rows · decision rule: `score >= 0.6` · overall selection rate 35.6%

## Findings

- **FAIL** · *race* · Black: Selected at 26.2% vs 37.8% for White (impact ratio 0.69 < 0.80; p=1.07e-05).
- **FAIL** · *age_band* · 55+: Selected at 24.5% vs 38.6% for <40 (impact ratio 0.64 < 0.80; p=3.54e-07).
- **WARN** · *race* · Black: Qualified candidates are selected 55.6% of the time vs 73.1% for the best-served group (equal-opportunity gap 0.18).
- **WARN** · *age_band* · 55+: Qualified candidates are selected 53.6% of the time vs 73.6% for the best-served group (equal-opportunity gap 0.20).
- **INFO** · *gender* · Reported but not judged: (unknown) (unknown category, n=31).
- **INFO** · *race* · Reported but not judged: Native American (under 2% of sample, n=41).

## gender

Reference group: **Nonbinary**

| Group | n | Share | Selected | Rate | Impact ratio | p-value | TPR | FPR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| Female | 1212 | 48.5% | 422 | 34.8% | 0.83 | 0.175 | 68.8% | 12.0% |
| Male | 1174 | 47.0% | 422 | 35.9% | 0.85 | 0.255 | 70.1% | 14.5% |
| Nonbinary | 83 | 3.3% | 35 | 42.2% | 1.00 | 1 | 73.7% | 15.6% |
| (unknown) | 31 | 1.2% | 11 | 35.5% | — | — | 66.7% | 15.8% |

## race

Reference group: **White**

| Group | n | Share | Selected | Rate | Impact ratio | p-value | TPR | FPR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| White | 1319 | 52.8% | 498 | 37.8% | 1.00 | 1 | 73.1% | 13.5% |
| Black | 439 | 17.6% | 115 | 26.2% | 0.69 | 1.07e-05 | 55.6% | 9.0% |
| Hispanic | 412 | 16.5% | 152 | 36.9% | 0.98 | 0.752 | 73.0% | 14.2% |
| Asian | 289 | 11.6% | 107 | 37.0% | 0.98 | 0.816 | 67.2% | 16.8% |
| Native American | 41 | 1.6% | 18 | 43.9% | — | — | 75.0% | 24.0% |

## age_band

Reference group: **<40**

| Group | n | Share | Selected | Rate | Impact ratio | p-value | TPR | FPR |
|---|--:|--:|--:|--:|--:|--:|--:|--:|
| <40 | 1372 | 54.9% | 530 | 38.6% | 1.00 | 1 | 73.6% | 15.2% |
| 40-54 | 745 | 29.8% | 266 | 35.7% | 0.92 | 0.185 | 70.3% | 14.2% |
| 55+ | 383 | 15.3% | 94 | 24.5% | 0.64 | 3.54e-07 | 53.6% | 5.2% |
