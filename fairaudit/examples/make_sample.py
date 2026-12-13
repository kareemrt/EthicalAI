"""Generate a synthetic hiring dataset with a known, planted bias.

The screening model below favours one group on purpose so the audit has
something real to find. No real people are represented.

    python examples/make_sample.py > examples/hiring_sample.csv
"""

import csv
import random
import sys

rng = random.Random(1607)  # seeded: same file every run (1607 = EEOC guideline part)

SEX = [("Female", 0.47), ("Male", 0.50), ("", 0.03)]                 # "" = not disclosed
RACE = [("White", 0.52), ("Black", 0.18), ("Hispanic", 0.17),
        ("Asian", 0.11), ("Native American", 0.01), ("", 0.01)]
# Planted bias: score penalty applied by the "model" to these groups.
PENALTY = {"Black": 7, "Hispanic": 3, "Female": 4}


def pick(options):
    return rng.choices([o for o, _ in options], [w for _, w in options])[0]


w = csv.writer(sys.stdout)
w.writerow(["applicant_id", "sex", "race", "years_experience", "score", "advanced"])
for i in range(1, 2001):
    sex, race = pick(SEX), pick(RACE)
    years = max(0, round(rng.gauss(6, 3)))
    merit = rng.gauss(60, 12) + years * 1.5
    score = merit - PENALTY.get(sex, 0) - PENALTY.get(race, 0)
    w.writerow([f"A{i:04d}", sex, race, years, round(score, 1), int(score >= 72)])
