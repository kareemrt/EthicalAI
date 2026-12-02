# Bias Audit Report

Source: `examples/hiring.csv` · 2,400 decisions

> Adverse impact detected in 3 of 3 attribute(s). Most affected: **Female · Hispanic** (impact ratio 0.47).

## sex

Reference group (highest selection rate): **Male**

| Group | N | Selected | Rate | Impact ratio | | p-value | Status | TPR | FPR |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| Nonbinary | 39 | 13 | 33.3% | 1.08 | `████████████████████` | 0.739 | ✅ ok | 84.6% | 7.7% |
| Male | 1171 | 361 | 30.8% | 1.00 | `████████████████████` | ref | ✅ ok | 72.2% | 6.3% |
| Female | 1190 | 252 | 21.2% | 0.69 | `██████████████░░░░░░` | <0.001 | 🚩 adverse | 53.1% | 2.4% |

Equal-opportunity gap (max − min TPR among qualified people): **19.2%**

_Excluded from baseline (<2% of data or unknown): Nonbinary_

## race

Reference group (highest selection rate): **White**

| Group | N | Selected | Rate | Impact ratio | | p-value | Status | TPR | FPR |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| White | 1068 | 316 | 29.6% | 1.00 | `████████████████████` | ref | ✅ ok | 69.2% | 5.3% |
| Asian | 351 | 92 | 26.2% | 0.89 | `██████████████████░░` | 0.225 | ✅ ok | 60.3% | 7.1% |
| Hispanic | 480 | 120 | 25.0% | 0.84 | `█████████████████░░░` | 0.063 | ✅ ok | 61.6% | 3.6% |
| (unknown) | 76 | 15 | 19.7% | 0.67 | `█████████████░░░░░░░` | 0.067 | ⚠️ watch | 64.7% | 6.8% |
| Black | 425 | 83 | 19.5% | 0.66 | `█████████████░░░░░░░` | <0.001 | 🚩 adverse | 50.6% | 0.0% |

Equal-opportunity gap (max − min TPR among qualified people): **18.6%**

_Excluded from baseline (<2% of data or unknown): (unknown)_

## sex × race

Reference group (highest selection rate): **Male · Hispanic**

| Group | N | Selected | Rate | Impact ratio | | p-value | Status | TPR | FPR |
|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| Nonbinary · Black | 2 | 1 | 50.0% | 1.49 | `████████████████████` | 0.622 | ✅ ok | 100.0% | 0.0% |
| Nonbinary · White | 17 | 6 | 35.3% | 1.05 | `████████████████████` | 0.878 | ✅ ok | 83.3% | 9.1% |
| Male · Hispanic | 239 | 80 | 33.5% | 1.00 | `████████████████████` | ref | ✅ ok | 75.5% | 6.2% |
| Nonbinary · Asian | 6 | 2 | 33.3% | 1.00 | `████████████████████` | 0.994 | ✅ ok | 100.0% | 20.0% |
| Male · White | 525 | 171 | 32.6% | 0.97 | `███████████████████░` | 0.806 | ✅ ok | 77.3% | 6.3% |
| Male · Asian | 182 | 56 | 30.8% | 0.92 | `██████████████████░░` | 0.557 | ✅ ok | 66.7% | 10.3% |
| Nonbinary · Hispanic | 13 | 4 | 30.8% | 0.92 | `██████████████████░░` | 0.840 | ✅ ok | 80.0% | 0.0% |
| Male · (unknown) | 36 | 10 | 27.8% | 0.83 | `█████████████████░░░` | 0.497 | ✅ ok | 60.0% | 15.4% |
| Female · White | 526 | 139 | 26.4% | 0.79 | `████████████████░░░░` | 0.046 | 🚩 adverse | 61.2% | 4.1% |
| Male · Black | 189 | 44 | 23.3% | 0.70 | `██████████████░░░░░░` | 0.021 | 🚩 adverse | 61.1% | 0.0% |
| Female · Asian | 163 | 34 | 20.9% | 0.62 | `████████████░░░░░░░░` | 0.006 | 🚩 adverse | 52.5% | 2.9% |
| Female · Black | 234 | 38 | 16.2% | 0.49 | `██████████░░░░░░░░░░` | <0.001 | 🚩 adverse | 41.8% | 0.0% |
| Female · Hispanic | 228 | 36 | 15.8% | 0.47 | `█████████░░░░░░░░░░░` | <0.001 | 🚩 adverse | 43.6% | 1.3% |
| Female · (unknown) | 39 | 5 | 12.8% | 0.38 | `████████░░░░░░░░░░░░` | 0.009 | ⚠️ watch | 71.4% | 0.0% |
| Nonbinary · (unknown) | 1 | 0 | 0.0% | 0.00 | `░░░░░░░░░░░░░░░░░░░░` | 0.479 | ⚠️ watch | — | 0.0% |

Equal-opportunity gap (max − min TPR among qualified people): **35.6%**

_Excluded from baseline (<2% of data or unknown): Female · (unknown), Male · (unknown), Nonbinary · (unknown), Nonbinary · Asian, Nonbinary · Black, Nonbinary · Hispanic, Nonbinary · White_

---

**How to read this.** Impact ratio = group selection rate ÷ reference rate. Below **0.8** fails the EEOC four-fifths rule. 🚩 = below 0.8 *and* significant (two-proportion z-test, p < 0.05); ⚠️ = below 0.8 but the sample is too small or noisy to be sure. This is a screening tool, not a legal determination.

