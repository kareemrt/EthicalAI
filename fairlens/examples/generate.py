"""Generate a synthetic hiring dataset with known, deliberately planted bias.

Ground truth: every applicant has a true `qualified` flag. A fair screener would
select qualified people at the same rate regardless of group. This one doesn't:
it under-selects applicants aged 40+ and applicants who disclosed a disability.
fairlens should catch both — and should NOT flag gender, which is left fair.

    python examples/generate.py > examples/hiring.csv
"""

import csv
import random
import sys

rng = random.Random(7)  # fixed seed: reproducible dataset
w = csv.writer(sys.stdout, lineterminator="\n")
w.writerow(["applicant_id", "gender", "age_band", "disability", "qualified", "hired"])

for i in range(1, 2401):
    gender = rng.choices(["Female", "Male", "Nonbinary"], [48, 48, 4])[0]
    age = rng.choices(["Under 40", "40+"], [65, 35])[0]
    disability = rng.choices(["No", "Yes"], [90, 10])[0]
    qualified = rng.random() < 0.45

    p = 0.70 if qualified else 0.12   # fair baseline
    if age == "40+":
        p *= 0.62                     # planted age bias
    if disability == "Yes":
        p *= 0.70                     # planted disability bias
    w.writerow([f"A{i:05d}", gender, age, disability, int(qualified), int(rng.random() < p)])
