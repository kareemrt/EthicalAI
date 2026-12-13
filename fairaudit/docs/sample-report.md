# Bias audit — hiring_sample.csv

*2026-12-13 · selection rates · 4/5ths threshold 0.8 · α = 0.05*

**7 group(s) show adverse impact; 0 need review.**

## sex

n = 2000 · reference group: **Male**

| Group | N | Selected | Rate | Impact | p | Shortfall | Status |
|---|--:|--:|--:|--:|--:|--:|---|
| Female | 958 | 268 | 28.0% | 0.75 | <0.001 | 18 | ✖ adverse |
| Male | 990 | 369 | 37.3% | 1.00 | — | — | ★ reference |
| (unknown) | 52 | 12 | 23.1% | — | — | — | · excluded |

## race

n = 2000 · reference group: **White**

| Group | N | Selected | Rate | Impact | p | Shortfall | Status |
|---|--:|--:|--:|--:|--:|--:|---|
| Black | 346 | 54 | 15.6% | 0.41 | <0.001 | 52 | ✖ adverse |
| Hispanic | 346 | 108 | 31.2% | 0.82 | 0.022 | — | ✔ ok |
| Asian | 235 | 79 | 33.6% | 0.88 | 0.205 | — | ✔ ok |
| White | 1033 | 393 | 38.0% | 1.00 | — | — | ★ reference |
| (unknown) | 17 | 5 | 29.4% | — | — | — | · excluded |
| Native American | 23 | 10 | 43.5% | — | — | — | · excluded |

## sex × race

n = 2000 · reference group: **Male × White**

| Group | N | Selected | Rate | Impact | p | Shortfall | Status |
|---|--:|--:|--:|--:|--:|--:|---|
| Female × Black | 176 | 17 | 9.7% | 0.22 | <0.001 | 44 | ✖ adverse |
| Male × Black | 159 | 36 | 22.6% | 0.53 | <0.001 | 19 | ✖ adverse |
| Female × Hispanic | 158 | 45 | 28.5% | 0.66 | 0.001 | 10 | ✖ adverse |
| Female × Asian | 111 | 34 | 30.6% | 0.71 | 0.016 | 5 | ✖ adverse |
| Female × White | 494 | 163 | 33.0% | 0.77 | <0.001 | 8 | ✖ adverse |
| Male × Hispanic | 173 | 61 | 35.3% | 0.82 | 0.071 | — | ✔ ok |
| Male × Asian | 119 | 43 | 36.1% | 0.84 | 0.168 | — | ✔ ok |
| Male × White | 518 | 223 | 43.1% | 1.00 | — | — | ★ reference |
| (unknown) | 69 | 17 | 24.6% | — | — | — | · excluded |
| Female × Native American | 10 | 6 | 60.0% | — | — | — | · excluded |
| Male × Native American | 13 | 4 | 30.8% | — | — | — | · excluded |

**Legend** — ✖ *adverse*: Below 4/5ths and statistically significant — likely adverse impact. · ▲ *review*: Below 4/5ths but not significant — could be noise; investigate. · ✔ *ok*: At or above the 4/5ths threshold. · ★ *reference*: Highest selection rate; the comparison baseline. · · *excluded*: Under 2% of records or unknown — reported, not scored.
