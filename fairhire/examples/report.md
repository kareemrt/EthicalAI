# Bias Audit Report

**7 categories show statistically significant adverse impact.**

- Applicants analysed: **2,400** (rows dropped for missing outcome: 0)
- Mode: **selection**
- Thresholds: impact ratio < 0.8, p < 0.05, categories under 2% excluded

## sex

| Category | Applicants | Selection rate | Impact ratio | p-value | Status |
|---|---:|---:|---:|---:|---|
| Male | 1,243 | 28.3% | 1.00 | — | ◆ reference |
| Female | 1,055 | 13.2% | 0.47 | <0.001 | ✖ adverse impact |

_Unknown category: 102 applicants._

## race

| Category | Applicants | Selection rate | Impact ratio | p-value | Status |
|---|---:|---:|---:|---:|---|
| Two or More Races | 103 | 27.2% | 1.00 | — | ◆ reference |
| Asian | 334 | 24.9% | 0.91 | 0.698 | ✓ ok |
| White | 1,088 | 23.5% | 0.87 | 0.399 | ✓ ok |
| Hispanic or Latino | 410 | 20.5% | 0.75 | 0.144 | ▲ watch |
| Black or African American | 316 | 7.6% | 0.28 | <0.001 | ✖ adverse impact |
| American Indian or Alaska Native | 19 | 31.6% | — | — | · excluded (small) |
| Native Hawaiian or Pacific Islander | 29 | 13.8% | — | — | · excluded (small) |

_Unknown category: 101 applicants._

## sex × race

| Category | Applicants | Selection rate | Impact ratio | p-value | Status |
|---|---:|---:|---:|---:|---|
| Male × White | 571 | 30.3% | 1.00 | — | ◆ reference |
| Male × Two or More Races | 57 | 29.8% | 0.98 | 1.000 | ✓ ok |
| Male × Asian | 168 | 29.8% | 0.98 | 0.924 | ✓ ok |
| Male × Hispanic or Latino | 215 | 27.9% | 0.92 | 0.541 | ✓ ok |
| Female × Asian | 155 | 17.4% | 0.57 | 0.001 | ✖ adverse impact |
| Female × White | 470 | 15.3% | 0.51 | <0.001 | ✖ adverse impact |
| Female × Hispanic or Latino | 179 | 12.8% | 0.42 | <0.001 | ✖ adverse impact |
| Male × Black or African American | 155 | 12.3% | 0.40 | <0.001 | ✖ adverse impact |
| Female × Black or African American | 140 | 2.1% | 0.07 | <0.001 | ✖ adverse impact |
| Female × American Indian or Alaska Native | 6 | 33.3% | — | — | · excluded (small) |
| Male × American Indian or Alaska Native | 13 | 30.8% | — | — | · excluded (small) |
| Male × Native Hawaiian or Pacific Islander | 14 | 28.6% | — | — | · excluded (small) |
| Female × Two or More Races | 42 | 16.7% | — | — | · excluded (small) |
| Female × Native Hawaiian or Pacific Islander | 14 | 0.0% | — | — | · excluded (small) |

_Unknown category: 201 applicants._
