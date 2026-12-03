"""Generate a synthetic résumé-screening dataset with a known, planted bias.

The "true" qualification is independent of demographics. The screening model's
score, however, leaks a penalty for applicants aged 55+ and for one group via a
proxy feature - the kind of bias a real audit is meant to catch.

    python examples/make_hiring_data.py > examples/hiring.csv
"""
import csv
import random
import sys

rng = random.Random(1)
GENDER = [("Female", 0.48), ("Male", 0.48), ("Nonbinary", 0.03), ("", 0.01)]
RACE = [("White", 0.52), ("Black", 0.18), ("Hispanic", 0.17), ("Asian", 0.11), ("Native American", 0.02)]
AGE = [("<40", 0.55), ("40-54", 0.30), ("55+", 0.15)]


def pick(options):
    return rng.choices([o for o, _ in options], [w for _, w in options])[0]


w = csv.writer(sys.stdout)
w.writerow(["applicant_id", "gender", "race", "age_band", "score", "qualified"])
for i in range(1, 2501):
    g, r, a = pick(GENDER), pick(RACE), pick(AGE)
    skill = rng.gauss(0, 1)
    qualified = skill + rng.gauss(0, 0.6) > 0.3
    bias = -0.55 * (a == "55+") - 0.35 * (r == "Black")
    score = 1 / (1 + 2.718281828 ** -(1.4 * skill + bias + rng.gauss(0, 0.5)))
    w.writerow([f"A{i:05d}", g, r, a, f"{score:.3f}", "yes" if qualified else "no"])
