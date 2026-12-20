"""Generate a synthetic hiring dataset with a known, deliberate bias.

No real people: every row is invented. The "model" below leans on a proxy
feature (career gap) that correlates with sex, the way real screening tools
have been caught doing. That makes it a good fixture for showing what an
audit catches.

    python examples/make_sample.py > examples/hiring.csv
"""

import csv
import random
import sys

rng = random.Random(144)  # fixed seed -> identical file every run

SEX = [("Female", 0.48), ("Male", 0.49), ("Nonbinary", 0.015), ("", 0.015)]
RACE = [("White", 0.44), ("Black", 0.18), ("Hispanic", 0.20), ("Asian", 0.15), ("", 0.03)]


def pick(options):
    r, acc = rng.random(), 0.0
    for value, weight in options:
        acc += weight
        if r < acc:
            return value
    return options[-1][0]


w = csv.writer(sys.stdout)
w.writerow(["applicant_id", "sex", "race", "years_experience", "career_gap",
            "score", "advanced", "qualified"])
for i in range(1, 2001):
    sex, race = pick(SEX), pick(RACE)
    skill = rng.gauss(0, 1)                      # true ability: same distribution for everyone
    years = max(0, round(4 + 2 * skill + rng.gauss(0, 2)))
    gap = rng.random() < (0.35 if sex == "Female" else 0.10)
    # The biased model: penalises career gaps and (via a zip-code proxy) some groups.
    score = 60 + 9 * skill - (8 if gap else 0) - (4 if race in ("Black", "Hispanic") else 0) + rng.gauss(0, 6)
    advanced = score > 63
    qualified = skill > 0.25
    w.writerow([f"A{i:04d}", sex, race, years, int(gap), round(score, 1),
                "yes" if advanced else "no", "yes" if qualified else "no"])
