"""Generate a synthetic resume-screening log with a known, injected bias.

The "model" scores candidates on true skill, but a proxy feature (think: a
gap in employment history, or a zip code) leaks group membership and docks
some groups' scores. Every candidate also has a ground-truth `qualified`
label, so the audit can show *who* the model is wrongly rejecting.

    python examples/make_sample.py > examples/hiring.csv
"""
import csv
import random
import sys

rng = random.Random(42)  # fixed seed: same file every time

SEX = [("Female", 0.49), ("Male", 0.495), ("Nonbinary", 0.015)]
RACE = [("White", 0.45), ("Black", 0.18), ("Hispanic", 0.20), ("Asian", 0.14), ("", 0.03)]  # "" = not disclosed
PENALTY = {"Female": 0.35, "Black": 0.45, "Hispanic": 0.15}  # the injected proxy bias, in score SDs


def pick(options):
    return rng.choices([o for o, _ in options], weights=[w for _, w in options])[0]


writer = csv.writer(sys.stdout)
writer.writerow(["applicant_id", "sex", "race", "score", "advanced", "qualified"])
for i in range(1, 2401):
    sex, race = pick(SEX), pick(RACE)
    skill = rng.gauss(0, 1)
    score = skill - PENALTY.get(sex, 0) - PENALTY.get(race, 0) + rng.gauss(0, 0.5)
    writer.writerow([f"A{i:05d}", sex, race, f"{score:.3f}", int(score > 0.4), int(skill > 0.3)])
