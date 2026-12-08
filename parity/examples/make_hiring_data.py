"""Generate a SYNTHETIC applicant-screening dataset for demos and tests.

No real people are represented. The generator plants two known biases so the
audit has something to find:

  * applicants aged 55+ are screened in less often than equally qualified peers
  * the screener is slightly harsher on women (subtle; borderline significant)

Run:  python examples/make_hiring_data.py > examples/hiring.csv
"""

import csv
import random
import sys

rng = random.Random(144)  # fixed seed -> reproducible file

SEX = [("Female", 0.48), ("Male", 0.50), ("Nonbinary", 0.02)]
RACE = [("White", 0.52), ("Black", 0.16), ("Hispanic", 0.18), ("Asian", 0.11), ("Two or more", 0.03)]
AGE = [("18-34", 0.42), ("35-54", 0.43), ("55+", 0.15)]


def pick(options):
    if rng.random() < 0.015:  # some applicants decline to self-identify
        return ""
    return rng.choices([o for o, _ in options], [w for _, w in options])[0]


def main(n=3000):
    w = csv.writer(sys.stdout)
    w.writerow(["applicant_id", "sex", "race", "age_band", "qualified", "screen_score", "advanced"])
    for i in range(1, n + 1):
        sex, race, age = pick(SEX), pick(RACE), pick(AGE)
        qualified = rng.random() < 0.45
        score = rng.gauss(68 if qualified else 50, 10)
        if age == "55+":
            score -= 9          # planted bias: age
        if sex == "Female":
            score -= 2.5        # planted bias: subtle sex penalty
        score = max(0, min(100, score))
        w.writerow([f"A{i:05d}", sex, race, age, "yes" if qualified else "no", f"{score:.1f}",
                    "yes" if score >= 62 else "no"])


if __name__ == "__main__":
    main()
