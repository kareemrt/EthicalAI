"""Run with:  python -m unittest discover -s tests"""
import csv
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fairaudit import Record, audit, run  # noqa: E402
from fairaudit.__main__ import main  # noqa: E402
from fairaudit.metrics import two_proportion_p  # noqa: E402
from fairaudit.report import RENDERERS  # noqa: E402

EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "hiring.csv")


def records(spec):
    """spec: {group: (n, selected)} -> list[Record] on attribute 'g'."""
    out = []
    for name, (n, k) in spec.items():
        out += [Record({"g": name}, i < k) for i in range(n)]
    return out


class Metrics(unittest.TestCase):
    def test_impact_ratio_against_highest_rate(self):
        a = audit(records({"A": (100, 50), "B": (100, 30)}), "g")
        self.assertEqual(a.reference, "A")
        b = next(g for g in a.groups if g.name == "B")
        self.assertAlmostEqual(b.impact_ratio, 0.6)
        self.assertEqual(b.status, "adverse")

    def test_four_fifths_boundary_is_ok(self):
        a = audit(records({"A": (1000, 500), "B": (1000, 400)}), "g")
        self.assertEqual(next(g for g in a.groups if g.name == "B").status, "ok")

    def test_below_threshold_but_not_significant_is_watch(self):
        a = audit(records({"A": (10, 5), "B": (10, 3)}), "g")
        self.assertEqual(next(g for g in a.groups if g.name == "B").status, "watch")

    def test_small_groups_never_become_reference(self):
        a = audit(records({"A": (500, 100), "B": (500, 90), "tiny": (5, 5)}), "g")
        self.assertEqual(a.reference, "A")
        self.assertTrue(next(g for g in a.groups if g.name == "tiny").small)

    def test_p_value_matches_known_result(self):
        # 50/100 vs 30/100 → z ≈ 2.887, two-sided p ≈ 0.00389
        self.assertAlmostEqual(two_proportion_p(50, 100, 30, 100), 0.00389, places=4)
        self.assertEqual(two_proportion_p(0, 0, 1, 1), 1.0)

    def test_error_rates(self):
        rows = [Record({"g": "A"}, s, q) for s, q in [(1, 1), (0, 1), (1, 0), (0, 0)]]
        g = audit(rows, "g").groups[0]
        self.assertEqual((g.tpr, g.fpr), (0.5, 0.5))


class EndToEnd(unittest.TestCase):
    def test_example_detects_injected_bias(self):
        audits = {a.attribute: a for a in run(EXAMPLE, ["sex", "race"], outcome="advanced", label="qualified")}
        self.assertEqual(set(audits), {"sex", "race", "sex × race"})
        status = {g.name: g.status for g in audits["race"].groups}
        self.assertEqual(status["Black"], "adverse")
        self.assertEqual(status["White"], "ok")
        self.assertEqual({g.name: g.status for g in audits["sex"].groups}["Female"], "adverse")

    def test_score_mode_uses_median(self):
        audits = run(EXAMPLE, ["sex"], score="score")
        total = sum(g.selected for g in audits[0].groups)
        self.assertAlmostEqual(total / 2400, 0.5, delta=0.01)

    def test_all_renderers(self):
        audits = run(EXAMPLE, ["sex", "race"], outcome="advanced", label="qualified")
        for name, render in RENDERERS.items():
            self.assertTrue(render(audits, EXAMPLE), name)
        self.assertIn("audits", json.loads(RENDERERS["json"](audits, "")))

    def test_cli_exit_codes(self):
        devnull = open(os.devnull, "w")
        stdout, sys.stdout = sys.stdout, devnull
        try:
            self.assertEqual(main([EXAMPLE, "-g", "race", "-o", "advanced"]), 0)
            self.assertEqual(main([EXAMPLE, "-g", "race", "-o", "advanced", "--strict"]), 1)
        finally:
            sys.stdout = stdout
            devnull.close()

    def test_missing_column_is_reported(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="") as f:
            csv.writer(f).writerows([["sex", "hired"], ["F", "1"]])
        try:
            with self.assertRaisesRegex(ValueError, "race"):
                run(f.name, ["race"], outcome="hired")
        finally:
            os.unlink(f.name)


if __name__ == "__main__":
    unittest.main()
