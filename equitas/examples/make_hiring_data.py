"""Generate a synthetic resume-screening dataset with a known, planted bias.

Fully synthetic - no real people. The "model" scores candidates on true
qualification plus noise, then quietly penalises two proxies a real screener
might learn from historical data: career gaps (which correlate with women) and
certain zip codes (which correlate with race). equitas should catch both.

    python examples/make_hiring_data.py > examples/hiring.csv
"""

import csv
import random
import sys

random.seed(2)
GENDERS = [("Female", 0.47), ("Male", 0.50), ("Non-binary", 0.03)]
RACES = [("White", 0.52), ("Black", 0.17), ("Hispanic", 0.19), ("Asian", 0.10), ("", 0.02)]
AGES = [("Under 40", 0.68), ("40+", 0.32)]


def pick(options):
    r, acc = random.random(), 0.0
    for value, p in options:
        acc += p
        if r < acc:
            return value
    return options[-1][0]


writer = csv.writer(sys.stdout)
writer.writerow(["applicant_id", "gender", "race", "age_band", "qualified", "score", "advanced"])
for i in range(1, 3001):
    gender, race, age = pick(GENDERS), pick(RACES), pick(AGES)
    skill = random.gauss(0, 1)                    # identical distribution for everyone
    career_gap = random.random() < (0.35 if gender == "Female" else 0.12)
    redlined_zip = random.random() < (0.50 if race in ("Black", "Hispanic") else 0.08)
    score = skill + random.gauss(0, 0.5) - 1.0 * career_gap - 0.8 * redlined_zip
    score = round(1 / (1 + 2.718281828 ** -score), 3)  # squash to 0..1
    writer.writerow([f"A{i:05d}", gender, race, age, int(skill > 0.2), score, int(score >= 0.5)])
