"""Generate a synthetic applicant file with a known, planted bias.

    python examples/generate_sample.py > examples/applicants.csv

The resume-screening "model" here quietly docks women and Black applicants,
so a correct audit should flag them. Seeded, so output is reproducible.
"""

import csv
import random
import sys

SEX = [("Male", 0.50), ("Female", 0.46), ("Unknown", 0.04)]
RACE = [
    ("White", 0.44), ("Hispanic or Latino", 0.19), ("Black or African American", 0.14),
    ("Asian", 0.13), ("Two or More Races", 0.04), ("Native Hawaiian or Pacific Islander", 0.01),
    ("American Indian or Alaska Native", 0.01), ("Declined", 0.04),
]
PENALTY = {"Female": 6.0, "Black or African American": 8.0}  # the planted bias


def pick(rng: random.Random, options: list[tuple[str, float]]) -> str:
    return rng.choices([o for o, _ in options], weights=[w for _, w in options])[0]


def main(n: int = 2400, seed: int = 7) -> None:
    rng = random.Random(seed)
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["applicant_id", "sex", "race", "score", "selected"])
    for i in range(1, n + 1):
        sex, race = pick(rng, SEX), pick(rng, RACE)
        score = rng.gauss(70, 12) - PENALTY.get(sex, 0) - PENALTY.get(race, 0)
        score = max(0, min(100, score))
        out.writerow([f"A{i:05d}", sex, race, f"{score:.1f}", int(score >= 76)])


if __name__ == "__main__":
    main()
