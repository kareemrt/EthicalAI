"""Run:  python -m unittest discover -s tests"""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fairlens import audit, to_html, to_json, to_markdown, to_svg  # noqa: E402
from fairlens.__main__ import main  # noqa: E402
from fairlens.metrics import FAIL, PASS, WARN, is_positive, two_proportion_p, wilson_interval  # noqa: E402

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "hiring.csv"


def rows(spec):
    """spec: {group: (n, selected)} -> list of row dicts."""
    out = []
    for g, (n, k) in spec.items():
        out += [{"g": g, "y": "1" if i < k else "0"} for i in range(n)]
    return out


class Stats(unittest.TestCase):
    def test_wilson_contains_point_estimate(self):
        lo, hi = wilson_interval(30, 100)
        self.assertLess(lo, 0.30)
        self.assertGreater(hi, 0.30)
        self.assertEqual(wilson_interval(0, 0), (0.0, 0.0))

    def test_p_value_bounds(self):
        self.assertAlmostEqual(two_proportion_p(50, 100, 50, 100), 1.0)
        self.assertLess(two_proportion_p(10, 100, 60, 100), 1e-6)

    def test_truthy(self):
        for v in ("1", "Yes", " hired ", "TRUE"):
            self.assertTrue(is_positive(v))
        for v in ("0", "no", "", "rejected"):
            self.assertFalse(is_positive(v))


class Audit(unittest.TestCase):
    def test_four_fifths_rule(self):
        # A: 60% selected, B: 30% -> impact ratio 0.5, clearly significant
        a = audit(rows({"A": (200, 120), "B": (200, 60)}), ["g"], "y")
        at = a.attributes[0]
        self.assertEqual(at.reference, "A")
        b = next(g for g in at.groups if g.group == "B")
        self.assertAlmostEqual(b.impact_ratio, 0.5)
        self.assertIn("significant", b.flags)
        self.assertEqual(a.status, FAIL)

    def test_fair_data_passes(self):
        a = audit(rows({"A": (200, 100), "B": (200, 95)}), ["g"], "y")
        self.assertEqual(a.status, PASS)

    def test_small_group_warns_not_fails(self):
        a = audit(rows({"A": (300, 150), "B": (10, 2)}), ["g"], "y")
        b = next(g for g in a.attributes[0].groups if g.group == "B")
        self.assertIn("small-sample", b.flags)
        self.assertEqual(a.status, WARN)

    def test_small_group_never_reference(self):
        a = audit(rows({"A": (300, 150), "B": (5, 5)}), ["g"], "y")
        self.assertEqual(a.attributes[0].reference, "A")

    def test_missing_column(self):
        with self.assertRaises(KeyError):
            audit(rows({"A": (5, 1)}), ["nope"], "y")


class Example(unittest.TestCase):
    """The synthetic dataset has planted age + disability bias and fair gender."""

    @classmethod
    def setUpClass(cls):
        import csv
        with EXAMPLE.open() as fh:
            cls.result = audit(list(csv.DictReader(fh)), ["gender", "age_band", "disability"], "hired", label="qualified")

    def test_detects_planted_bias(self):
        status = {a.attribute: a.status for a in self.result.attributes}
        self.assertEqual(status, {"gender": PASS, "age_band": FAIL, "disability": FAIL})

    def test_renderers(self):
        self.assertIn("age_band", to_markdown(self.result))
        self.assertEqual(json.loads(to_json(self.result))["status"], FAIL)
        self.assertTrue(to_html(self.result).startswith("<!doctype html>"))
        self.assertIn("<svg", to_svg(self.result.attributes[0]))

    def test_cli_exit_code(self):
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(EXAMPLE), "-a", "gender", "-y", "hired"]), 0)
            self.assertEqual(main([str(EXAMPLE), "-a", "age_band", "-y", "hired"]), 1)


if __name__ == "__main__":
    unittest.main()
