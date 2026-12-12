# Bias audit — `hired`

**Overall: ❌ FAIL** · 2,400 decisions · threshold 0.8 (four-fifths rule)

## ✅ gender

Reference group: **Nonbinary** · overall selection rate 30.9%

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|--:|--:|---|--:|--:|--:|--:|:-:|
| Nonbinary | 94 | 32 | 34.0% (25.3%–44.1%) | 1.00 | — | 55.3% | 12.8% | ✅ |
| Male | 1,133 | 360 | 31.8% (29.1%–34.5%) | 0.93 | 0.65 | 56.8% | 7.9% | ✅ |
| Female | 1,173 | 350 | 29.8% (27.3%–32.5%) | 0.88 | 0.393 | 55.4% | 9.7% | ✅ |

## ❌ age_band

Reference group: **Under 40** · overall selection rate 30.9%

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|--:|--:|---|--:|--:|--:|--:|:-:|
| Under 40 | 1,558 | 554 | 35.6% (33.2%–38.0%) | 1.00 | — | 66.2% | 9.6% | ✅ |
| 40+ | 842 | 188 | 22.3% (19.6%–25.3%) | 0.63 | 2.18e-11 | 38.1% | 8.0% | ❌ |

- **40+**: impact ratio below threshold; gap is statistically significant; qualified candidates selected less often

## ❌ disability

Reference group: **No** · overall selection rate 30.9%

| Group | n | Selected | Rate (95% CI) | Impact ratio | p-value | TPR | FPR | Status |
|---|--:|--:|---|--:|--:|--:|--:|:-:|
| No | 2,150 | 691 | 32.1% (30.2%–34.1%) | 1.00 | — | 58.1% | 9.3% | ✅ |
| Yes | 250 | 51 | 20.4% (15.9%–25.8%) | 0.63 | 0.000144 | 37.8% | 6.5% | ❌ |

- **Yes**: impact ratio below threshold; gap is statistically significant; qualified candidates selected less often

---
*Impact ratio = group selection rate ÷ reference group rate. Below the threshold suggests adverse impact; a p-value < 0.05 means the gap is unlikely to be chance. This report is evidence for human review, not a legal determination.*
