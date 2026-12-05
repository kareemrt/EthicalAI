# Bias audit: `hiring.csv`

**3 groups show statistically significant adverse impact.**

2,400 rows audited · outcome `advanced` · selection rate · four-fifths threshold 0.8 · α = 0.05 (Fisher exact) · groups under 2% excluded · 2026-12-05

## sex

| Group | n | Share | Rate (95% CI) | Impact ratio | p | Status |
|---|--:|--:|--:|--:|--:|---|
| Male | 1,231 | 51.3% | 33.9% (31%–37%) | 1.000 | — | ◆ reference |
| Female | 1,144 | 47.7% | 25.9% (23%–28%) | 0.764 | <0.001 | ✗ adverse |
| Non-binary | 25 | 1.0% | 32.0% (17%–52%) | — | — | · excluded — under 2% of sample |

## race

| Group | n | Share | Rate (95% CI) | Impact ratio | p | Status |
|---|--:|--:|--:|--:|--:|---|
| Asian | 292 | 12.2% | 32.5% (27%–38%) | 1.000 | — | ◆ reference |
| White | 1,259 | 52.5% | 32.2% (30%–35%) | 0.989 | 0.945 | ✓ pass |
| Hispanic | 417 | 17.4% | 30.0% (26%–35%) | 0.921 | 0.509 | ✓ pass |
| Black | 361 | 15.0% | 19.4% (16%–24%) | 0.596 | <0.001 | ✗ adverse |
| (unknown) | 71 | 3.0% | 36.6% (26%–48%) | — | — | · excluded — category unknown |

## age_band

| Group | n | Share | Rate (95% CI) | Impact ratio | p | Status |
|---|--:|--:|--:|--:|--:|---|
| Under 40 | 1,614 | 67.2% | 35.1% (33%–37%) | 1.000 | — | ◆ reference |
| 40 and over | 786 | 32.8% | 19.7% (17%–23%) | 0.562 | <0.001 | ✗ adverse |
