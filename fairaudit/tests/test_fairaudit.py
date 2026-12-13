"""Run with:  python -m unittest discover -s tests"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from fairaudit.cli import main
from fairaudit.data import load, parse_bool
from fairaudit.metrics import UNKNOWN, audit_attribute, median_split, two_proportion_p

SAMPLE = Path(__file__).resolve().parent.parent / "examples" / "hiring_sample.csv"


def groups(audit):
    return {g.group: g for g in audit.groups}


class Metrics(unittest.TestCase):
    def test_textbook_four_fifths_example(self):
        # EEOC Q&A example: 48/80 white (60%) vs 12/40 Black (30%) -> ratio 0.5
        labels = ["W"] * 80 + ["B"] * 40
        outs = [True] * 48 + [False] * 32 + [True] * 12 + [False] * 28
        g = groups(audit_attribute("race", labels, outs))
        self.assertEqual(g["W"].status, "reference")
        self.assertAlmostEqual(g["B"].impact_ratio, 0.5)
        self.assertEqual(g["B"].status, "adverse")
        self.assertEqual(g["B"].shortfall, 8)  # 0.8 * 0.6 * 40 = 19.2 -> 20 - 12

    def test_small_gap_needs_review_not_alarm(self):
        labels = ["A"] * 10 + ["B"] * 10
        outs = [True] * 5 + [False] * 5 + [True] * 3 + [False] * 7
        self.assertEqual(groups(audit_attribute("x", labels, outs))["B"].status, "review")

    def test_equal_rates_are_ok(self):
        labels = ["A", "B"] * 50
        outs = [True, True, False, False] * 25
        g = groups(audit_attribute("x", labels, outs))
        self.assertEqual({r.status for r in g.values()}, {"reference", "ok"})

    def test_unknown_and_tiny_groups_excluded(self):
        labels = ["A"] * 60 + ["B"] * 39 + ["C"] + [UNKNOWN] * 5
        outs = [True] * 105
        g = groups(audit_attribute("x", labels, outs))
        self.assertEqual(g["C"].status, "excluded")
        self.assertEqual(g[UNKNOWN].status, "excluded")

    def test_p_value_bounds(self):
        self.assertAlmostEqual(two_proportion_p(5, 10, 5, 10), 1.0)
        self.assertLess(two_proportion_p(90, 100, 10, 100), 1e-6)
        self.assertEqual(two_proportion_p(0, 0, 1, 1), 1.0)

    def test_median_split(self):
        self.assertEqual(median_split([1, 2, 3, 4]), [False, False, True, True])
        self.assertEqual(median_split([1, 2, 3]), [False, False, True])


class Data(unittest.TestCase):
    def test_parse_bool(self):
        self.assertTrue(parse_bool(" Hired ", 2))
        self.assertFalse(parse_bool("0", 2))
        with self.assertRaises(ValueError):
            parse_bool("maybe", 2)

    def test_intersection_labels(self):
        ds = load(SAMPLE, outcome="advanced")
        labels = ds.labels(["sex", "race"])
        self.assertIn("Female × Black", labels)
        self.assertIn(UNKNOWN, labels)


class Cli(unittest.TestCase):
    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([str(SAMPLE), *argv])
        return code, buf.getvalue()

    def test_finds_planted_bias_and_fails_ci(self):
        code, out = self.run_cli("--outcome", "advanced", "--by", "race", "--fail")
        self.assertEqual(code, 2)
        self.assertIn("Black", out)

    def test_score_mode_and_reports(self):
        with tempfile.TemporaryDirectory() as d:
            paths = [Path(d, f"r.{ext}") for ext in ("md", "html", "json")]
            code, _ = self.run_cli("--score", "score", "--by", "sex",
                                   *[a for p in paths for a in ("-o", str(p))])
            self.assertEqual(code, 0)
            self.assertIn("<svg", paths[1].read_text())
            self.assertEqual(json.loads(paths[2].read_text())["mode"], "scoring")

    def test_bad_column_is_friendly_error(self):
        code, _ = self.run_cli("--outcome", "nope", "--by", "sex")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
