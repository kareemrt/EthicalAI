"""Generate a synthetic hiring dataset with known, planted bias.

Run:  python examples/generate.py            -> examples/hiring.csv

Every applicant gets a "true" qualification drawn from the same distribution
regardless of demographics. A simulated resume-screening model then adds
penalties a real model could have learned from historical data (career gaps,
name proxies, graduation year). The audit should rediscover those penalties.
"""

import csv
import random
from pathlib import Path

SEED, N = 7, 2400
SEX = {"Female": 0.48, "Male": 0.50, "Non-binary": 0.012}
RACE = {"White": 0.52, "Black": 0.16, "Hispanic": 0.18, "Asian": 0.11, "": 0.03}
AGE = {"Under 40": 0.68, "40 and over": 0.32}

# Planted bias, in score points (qualification ~ N(60, 12)).
PENALTY = {"Female": 3, "Black": 7, "Hispanic": 2, "40 and over": 6}


def pick(rng: random.Random, dist: dict[str, float]) -> str:
    return rng.choices(list(dist), weights=list(dist.values()))[0]


def main(path: Path = Path(__file__).with_name("hiring.csv")) -> None:
    rng = random.Random(SEED)
    people = []
    for i in range(1, N + 1):
        sex, race, age = pick(rng, SEX), pick(rng, RACE), pick(rng, AGE)
        score = rng.gauss(60, 12) - sum(PENALTY.get(v, 0) for v in (sex, race, age))
        people.append({"applicant_id": f"A{i:05d}", "sex": sex, "race": race,
                       "age_band": age, "score": round(min(100, max(0, score)), 1)})
    cutoff = sorted(p["score"] for p in people)[int(N * 0.7)]  # top 30% advance
    for p in people:
        p["advanced"] = "yes" if p["score"] >= cutoff else "no"

    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(people[0]))
        writer.writeheader()
        writer.writerows(people)
    print(f"wrote {len(people):,} applicants to {path}")


if __name__ == "__main__":
    main()
