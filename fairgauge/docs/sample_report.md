# FairGauge bias audit

**Adverse impact found.** At least one group is selected at less than 80% of the rate of the most-selected group, and the gap is unlikely to be chance (p < 0.05). Investigate before relying on this system for decisions about people.

_2,000 decisions · overall selection rate 29.2% · 8 adverse · 0 watch_

## sex

30 records with an unknown or blank category were left out of the comparison.

| Group | n | Selected | Rate | 95% CI | Impact ratio | p | TPR | FPR | Status |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Male | 977 | 313 | 32.0% | 29%–35% | 1.00 | — | 66.5% | 9.6% | reference |
| Female | 961 | 254 | 26.4% | 24%–29% | 0.83 | 0.007 | 58.4% | 4.7% | ok |
| Nonbinary | 32 | 9 | 28.1% | 16%–45% | 0.88 | 0.640 | 54.5% | 14.3% | too small |

## race

66 records with an unknown or blank category were left out of the comparison.

| Group | n | Selected | Rate | 95% CI | Impact ratio | p | TPR | FPR | Status |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Asian | 315 | 116 | 36.8% | 32%–42% | 1.00 | — | 75.2% | 10.2% | reference |
| White | 855 | 283 | 33.1% | 30%–36% | 0.90 | 0.233 | 68.3% | 9.4% | ok |
| Black | 331 | 75 | 22.7% | 18%–27% | 0.62 | <0.001 | 59.5% | 2.8% | ▲ adverse |
| Hispanic | 433 | 92 | 21.2% | 18%–25% | 0.58 | <0.001 | 44.5% | 4.4% | ▲ adverse |

## sex × race

95 records with an unknown or blank category were left out of the comparison.

| Group | n | Selected | Rate | 95% CI | Impact ratio | p | TPR | FPR | Status |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|
| Male · Asian | 148 | 63 | 42.6% | 35%–51% | 1.00 | — | 77.8% | 16.5% | reference |
| Male · White | 422 | 154 | 36.5% | 32%–41% | 0.86 | 0.190 | 72.3% | 13.3% | ok |
| Female · Asian | 154 | 47 | 30.5% | 24%–38% | 0.72 | 0.030 | 70.5% | 4.3% | ▲ adverse |
| Female · White | 408 | 123 | 30.1% | 26%–35% | 0.71 | 0.006 | 64.7% | 5.5% | ▲ adverse |
| Male · Black | 171 | 46 | 26.9% | 21%–34% | 0.63 | 0.003 | 65.6% | 3.7% | ▲ adverse |
| Female · Hispanic | 212 | 49 | 23.1% | 18%–29% | 0.54 | <0.001 | 46.2% | 5.8% | ▲ adverse |
| Male · Hispanic | 206 | 39 | 18.9% | 14%–25% | 0.44 | <0.001 | 43.9% | 2.4% | ▲ adverse |
| Female · Black | 152 | 28 | 18.4% | 13%–25% | 0.43 | <0.001 | 51.0% | 2.0% | ▲ adverse |
| Nonbinary · Asian | 5 | 4 | 80.0% | 38%–96% | 1.88 | 0.097 | 100.0% | 50.0% | too small |
| Nonbinary · Hispanic | 8 | 2 | 25.0% | 7%–59% | 0.59 | 0.326 | 25.0% | 25.0% | too small |
| Nonbinary · White | 14 | 3 | 21.4% | 8%–48% | 0.50 | 0.124 | 50.0% | 10.0% | too small |
| Nonbinary · Black | 5 | 0 | 0.0% | 0%–43% | 0.00 | 0.057 | — | 0.0% | too small |


<sub>FairGauge is a screening tool, not a legal opinion. The four-fifths rule is a rule of thumb; a passing result does not prove a system is fair, and a failing one does not prove intent. Pair it with domain review and, where the law requires, an independent auditor.</sub>

