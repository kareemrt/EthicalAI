# Bias audit · hiring.csv

> ❌ **Adverse impact detected**

- **Decisions audited:** 3,000
- **Outcome rule:** binary decision
- **Overall selection rate:** 38.2%
- **Generated:** 2026-12-01 by equitas

## Key findings

- **Female · Black** (gender × race) is selected at 26.8% vs Male · Asian - an impact ratio of 0.559, statistically significant (p <0.001).
- **Female · Hispanic** (gender × race) is selected at 29.3% vs Male · Asian - an impact ratio of 0.611, statistically significant (p <0.001).
- **Black** (race) is selected at 30.4% vs Asian - an impact ratio of 0.690, statistically significant (p <0.001).
- **Male · Hispanic** (gender × race) is selected at 33.8% vs Male · Asian - an impact ratio of 0.704, statistically significant (p 0.004).
- **Male · Black** (gender × race) is selected at 34.3% vs Male · Asian - an impact ratio of 0.714, statistically significant (p 0.007).
- **Hispanic** (race) is selected at 32.1% vs Asian - an impact ratio of 0.727, statistically significant (p <0.001).
- **Female · White** (gender × race) is selected at 38.2% vs Male · Asian - an impact ratio of 0.796, statistically significant (p 0.027).
- **Non-binary · Black** (gender × race) has an impact ratio of 0.544, but too little data to be conclusive (small sample) - monitor.
- **Non-binary · White** (gender × race) has an impact ratio of 0.667, but too little data to be conclusive (small sample) - monitor.
- **Non-binary · (unknown)** (gender × race) has an impact ratio of 0.695, but too little data to be conclusive (unknown category, small sample) - monitor.
- **Female · (unknown)** (gender × race) has an impact ratio of 0.772, but too little data to be conclusive (unknown category, small sample) - monitor.

## gender

Reference group: **Male** · status ✅

![Impact ratio by gender](img/impact-gender.svg)

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value || TPR | FPR | Status |
|---|---:|---:|---|---:|---:||---:|---:|:---:|
| Male | 1,480 | 619 | 41.8% (39.3%–44.4%) | 1.000 | ref | 77.3% | 15.0% | ✅ |
| Female | 1,426 | 495 | 34.7% (32.3%–37.2%) | 0.830 | <0.001 | 67.6% | 10.3% | ✅ |
| Non-binary | 94 | 32 | 34.0% (25.3%–44.1%) | 0.814 | 0.137 | 57.5% | 16.7% | ✅ |

Equal-opportunity gap (TPR spread): **19.8%** · false-positive-rate spread: **6.4%**

## race

Reference group: **Asian** · status ❌

![Impact ratio by race](img/impact-race.svg)

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value || TPR | FPR | Status |
|---|---:|---:|---|---:|---:||---:|---:|:---:|
| Asian | 279 | 123 | 44.1% (38.4%–50.0%) | 1.000 | ref | 75.0% | 17.9% | ✅ |
| White | 1,573 | 660 | 42.0% (39.5%–44.4%) | 0.952 | 0.507 | 76.5% | 13.9% | ✅ |
| (unknown) *(unknown category, small sample)* | 58 | 22 | 37.9% (26.6%–50.8%) | 0.860 | 0.389 | 68.2% | 19.4% | ✅ |
| Hispanic | 574 | 184 | 32.1% (28.4%–36.0%) | 0.727 | <0.001 | 63.8% | 10.5% | ❌ |
| Black | 516 | 157 | 30.4% (26.6%–34.5%) | 0.690 | <0.001 | 64.8% | 8.8% | ❌ |

Equal-opportunity gap (TPR spread): **12.7%** · false-positive-rate spread: **9.0%**

## gender × race

Reference group: **Male · Asian** · status ❌

![Impact ratio by gender × race](img/impact-gender-race.svg)

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value || TPR | FPR | Status |
|---|---:|---:|---|---:|---:||---:|---:|:---:|
| Non-binary · Asian *(small sample)* | 2 | 2 | 100.0% (34.2%–100.0%) | 2.086 | 0.235 | 100.0% | - | ✅ |
| Male · Asian | 146 | 70 | 47.9% (40.0%–56.0%) | 1.000 | ref | 84.6% | 18.5% | ✅ |
| Male · White | 750 | 349 | 46.5% (43.0%–50.1%) | 0.971 | 0.754 | 81.0% | 16.1% | ✅ |
| Non-binary · Hispanic *(small sample)* | 16 | 7 | 43.8% (23.1%–66.8%) | 0.913 | 0.750 | 71.4% | 22.2% | ✅ |
| Male · (unknown) *(unknown category, small sample)* | 28 | 11 | 39.3% (23.6%–57.6%) | 0.819 | 0.400 | 77.8% | 21.1% | ✅ |
| Female · Asian | 131 | 51 | 38.9% (31.0%–47.5%) | 0.812 | 0.131 | 63.9% | 17.1% | ✅ |
| Female · White | 773 | 295 | 38.2% (34.8%–41.6%) | 0.796 | 0.027 | 72.7% | 12.0% | ❌ |
| Female · (unknown) *(unknown category, small sample)* | 27 | 10 | 37.0% (21.5%–55.8%) | 0.772 | 0.296 | 63.6% | 18.8% | ⚠️ |
| Male · Black | 254 | 87 | 34.3% (28.7%–40.3%) | 0.714 | 0.007 | 71.9% | 11.4% | ❌ |
| Male · Hispanic | 302 | 102 | 33.8% (28.7%–39.3%) | 0.704 | 0.004 | 66.4% | 13.4% | ❌ |
| Non-binary · (unknown) *(unknown category, small sample)* | 3 | 1 | 33.3% (6.1%–79.2%) | 0.695 | 1.000 | 50.0% | 0.0% | ⚠️ |
| Non-binary · White *(small sample)* | 50 | 16 | 32.0% (20.8%–45.8%) | 0.667 | 0.050 | 60.0% | 13.3% | ⚠️ |
| Female · Hispanic | 256 | 75 | 29.3% (24.1%–35.1%) | 0.611 | <0.001 | 60.6% | 6.1% | ❌ |
| Female · Black | 239 | 64 | 26.8% (21.6%–32.7%) | 0.559 | <0.001 | 60.6% | 4.8% | ❌ |
| Non-binary · Black *(small sample)* | 23 | 6 | 26.1% (12.5%–46.5%) | 0.544 | 0.050 | 33.3% | 21.4% | ⚠️ |

Equal-opportunity gap (TPR spread): **24.1%** · false-positive-rate spread: **13.7%**

## Method

- **Impact ratio** = group selection rate ÷ reference group rate. Below **0.80** fails the EEOC four-fifths rule (also the metric NYC Local Law 144 requires).
- **p-value** compares each group to the reference (Fisher exact for sparse cells, otherwise two-proportion z-test). ❌ = ratio below threshold **and** p < 0.05.
- Groups under 30 people or 2% of the data (*small sample*) and missing values (*unknown category*) are reported, but never used as the reference and never escalated to ❌.
- An audit measures outcomes, not intent. A clean result is evidence, not proof, of fairness.
