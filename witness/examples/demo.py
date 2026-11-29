"""End-to-end demo: log 300 loan decisions, audit oversight, then tamper.

    python examples/demo.py          # run in a temp folder
    python examples/demo.py --keep   # also leave decisions.jsonl and
                                     # decisions.tampered.jsonl here for the CLI

Two lending models share one log. `credit-v3` gets real human review;
`fastlane-v1` has a reviewer who clicks "approve" in three seconds.
Then someone quietly rewrites a denial into an approval.
"""

import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from witness import Trail, analyze, verify
from witness.chain import read

KEY = "demo-key-keep-me-in-a-vault"
rng = random.Random(7)


def simulate(trail: Trail) -> None:
    for i in range(300):
        model = "credit-v3" if i % 2 else "fastlane-v1"
        score = rng.random()
        decision = "approve" if score > 0.4 else "deny"
        applicant = {"id": 10_000 + i, "income": rng.randint(18, 140) * 1000}
        fields = {"model": model, "decision": decision, "score": round(score, 3),
                  "sealed": {"applicant": applicant}}
        if model == "credit-v3":
            if decision == "deny" or rng.random() < 0.3:  # every denial reviewed
                fields.update(reviewer=rng.choice(["ana", "kofi", "mei"]),
                              review_seconds=rng.randint(35, 240),
                              overridden=rng.random() < 0.12)
        else:
            if rng.random() < 0.8:  # most, but not all, get a "review"
                fields.update(reviewer="ops-bot-queue",
                              review_seconds=rng.randint(2, 5), overridden=False)
        trail.record(**fields)


def main() -> None:
    keep = "--keep" in sys.argv
    workdir = Path.cwd() if keep else Path(tempfile.mkdtemp())
    log = workdir / "decisions.jsonl"
    log.unlink(missing_ok=True)
    trail = Trail(log, key=KEY)
    simulate(trail)
    anchor = trail.anchor
    print(f"Logged {trail.seq} decisions → {log}")
    print(f"Published anchor: {anchor[:24]}…\n")

    print("── Oversight audit ──")
    for s in analyze(e for _, e, _ in read(log)):
        print(f"{s.model:<12} reviewed {s.coverage:>4.0%}  overrides {s.override_rate:>5.1%}  "
              f"median {s.median_review or 0:>4.0f}s")
        for f in s.flags:
            print(f"   ⚠ {f}")

    print("\n── Integrity before tampering ──")
    rep = verify(log, key=KEY, anchors=[anchor])
    print("intact" if rep.ok else "TAMPERED", f"({rep.entries} entries)")

    if keep:
        shutil.copy(log, workdir / "decisions.intact.jsonl")
    # Flip one denial to an approval, the way an insider might.
    lines = log.read_text().splitlines()
    for i, line in enumerate(lines):
        entry = json.loads(line)
        if entry["data"]["decision"] == "deny" and entry["seq"] > 100:
            entry["data"]["decision"] = "approve"
            lines[i] = json.dumps(entry, separators=(",", ":"))
            break
    log.write_text("\n".join(lines) + "\n")

    print("\n── Integrity after editing one line ──")
    rep = verify(log, key=KEY, anchors=[anchor])
    print("intact" if rep.ok else "TAMPERED", f"— first break at {rep.problems[0]}")
    if keep:
        log.rename(workdir / "decisions.tampered.jsonl")
        (workdir / "decisions.intact.jsonl").rename(log)
        print(f"\nKept {log.name} and decisions.tampered.jsonl (key: {KEY!r})")
    else:
        shutil.rmtree(workdir)


if __name__ == "__main__":
    main()
