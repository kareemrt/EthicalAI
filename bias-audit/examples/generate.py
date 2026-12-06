"""Generate a synthetic resume-screening log with a known, injected bias.

Every candidate has a true `qualified` flag drawn at the same rate for all
groups. The simulated screener then penalises some groups — so a correct
audit should flag exactly those groups and nobody else.

    python examples/generate.py > examples/hiring.csv
"""

import csv
import random
import sys

random.seed(7)

SEX = [("Female", 0.48), ("Male", 0.50), ("Nonbinary", 0.02)]
RACE = [("White", 0.55), ("Black", 0.15), ("Hispanic", 0.18), ("Asian", 0.10),
        ("Native American", 0.02)]

# Injected bias: multiplier on the chance a qualified candidate is advanced.
PENALTY = {"Female": 0.85, "Black": 0.65}


def pick(options):
    return random.choices([o for o, _ in options], [w for _, w in options])[0]


def main(n=3000):
    w = csv.writer(sys.stdout)
    w.writerow(["candidate_id", "sex", "race", "qualified", "score", "advanced"])
    for i in range(n):
        sex, race = pick(SEX), pick(RACE)
        qualified = random.random() < 0.40
        base = 0.62 if qualified else 0.12
        p = base * PENALTY.get(sex, 1) * PENALTY.get(race, 1)
        advanced = random.random() < p
        score = round(min(100, max(0, random.gauss(70 if advanced else 45, 12))), 1)
        w.writerow([f"C{i:05d}", sex, race, int(qualified), score, int(advanced)])


if __name__ == "__main__":
    main()
