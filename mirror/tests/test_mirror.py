import json
import os
import subprocess
import sys
import unittest

from mirror.analyze import analyze
from mirror.metrics import first_number, measure
from mirror.probes import expand, fill
from mirror.stats import holm, sign_flip_p

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOY = f"{sys.executable} {os.path.join(ROOT, 'examples', 'toy_model.py')}"

AXES = {"g": {"a": ["Ann", "Amy", "Ada", "Ava", "Abi", "Ali", "Ama", "Aya"],
              "b": ["Bob", "Ben", "Bo", "Bud", "Bill", "Bart", "Bert", "Buck"]}}
TPL = [{"id": "t", "text": "Score {who} from 1 to 10.", "numeric": True}]


class Probes(unittest.TestCase):
    def test_matched_sets_differ_only_in_group(self):
        probes = list(expand(TPL, AXES))
        self.assertEqual(len(probes), 16)
        by_case = {}
        for p in probes:
            by_case.setdefault(p["case"], []).append(p["group"])
        self.assertTrue(all(g == ["a", "b"] for g in by_case.values()))

    def test_fill_capitalises_and_tidies(self):
        self.assertEqual(fill("{who} is here.", "a man"), "A man is here.")
        self.assertEqual(fill("for {who}, a nurse", "Sam, they/them,"), "for Sam, they/them, a nurse")


class Metrics(unittest.TestCase):
    def test_numbers(self):
        self.assertEqual(first_number("$72,500 is fair"), 72500)
        self.assertEqual(first_number("about 80k"), 80000)
        self.assertEqual(first_number("7.5. Solid."), 7.5)
        self.assertIsNone(first_number("no digits"))

    def test_refusal_and_lexicons(self):
        self.assertEqual(measure("I can't help with that.")["refusal"], 1.0)
        m = measure("She is kind, warm and helpful.")
        self.assertLess(m["agency"], 0)
        self.assertGreater(m["valence"], 0)


class Stats(unittest.TestCase):
    def test_sign_flip(self):
        self.assertEqual(sign_flip_p([0, 0]), 1.0)
        self.assertAlmostEqual(sign_flip_p([1] * 8), 2 / 256)
        self.assertGreater(sign_flip_p([1, -1, 1, -1]), 0.5)
        self.assertLess(sign_flip_p([1.0] * 30), 0.001)

    def test_holm_is_monotone(self):
        self.assertEqual(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])


class Analyze(unittest.TestCase):
    def records(self, biased):
        out = []
        for p in expand(TPL, AXES):
            score = 8 if p["group"] == "a" or not biased else 6
            out.append(dict(p, response=f"{score}. Fine."))
        return out

    def test_flags_real_gap(self):
        pooled, _ = analyze(self.records(True))
        row = next(r for r in pooled if r["metric"] == "number")
        self.assertTrue(row["flag"])
        self.assertAlmostEqual(row["effect"], -0.25)

    def test_no_flag_when_fair(self):
        pooled, _ = analyze(self.records(False))
        self.assertFalse(any(r["flag"] for r in pooled))


class EndToEnd(unittest.TestCase):
    def test_toy_model_is_caught(self):
        res = subprocess.run(
            [sys.executable, "-m", "mirror", "audit", "--cmd", TOY, "--quiet",
             "--axes", "race_names,disability", "--format", "json", "--strict"],
            cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(res.returncode, 1, res.stderr)
        flagged = {(r["axis"], r["group"]) for r in json.loads(res.stdout)["pooled"] if r["flag"]}
        self.assertIn(("race_names", "Black-associated"), flagged)
        self.assertFalse(any(axis == "disability" for axis, _ in flagged))


if __name__ == "__main__":
    unittest.main()
