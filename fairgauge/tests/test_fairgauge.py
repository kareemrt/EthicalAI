import json
import os
import tempfile
import unittest

from fairgauge import Config, audit, load_csv
from fairgauge.cli import main
from fairgauge.data import binarize
from fairgauge.report import to_html, to_json, to_markdown
from fairgauge.stats import two_prop_pvalue, wilson

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "..", "examples", "hiring.csv")


def rows(spec):
    """spec: {group: (n, selected)} -> list of rows with a yes/no decision."""
    out = []
    for g, (n, sel) in spec.items():
        out += [{"g": g, "d": "yes" if i < sel else "no"} for i in range(n)]
    return out


class Stats(unittest.TestCase):
    def test_wilson_contains_rate(self):
        lo, hi = wilson(30, 100)
        self.assertLess(lo, 0.3)
        self.assertGreater(hi, 0.3)
        self.assertAlmostEqual(lo, 0.2189, places=3)

    def test_pvalue_extremes(self):
        self.assertAlmostEqual(two_prop_pvalue(50, 100, 50, 100), 1.0)
        self.assertLess(two_prop_pvalue(10, 100, 60, 100), 1e-10)
        self.assertEqual(two_prop_pvalue(0, 0, 5, 10), 1.0)


class Binarize(unittest.TestCase):
    def test_yes_no(self):
        self.assertEqual(binarize(["yes", "No", "1"])[0], [True, False, True])

    def test_median_rule(self):
        decided, rule = binarize(["0.1", "0.5", "0.9"])
        self.assertEqual(decided, [False, False, True])
        self.assertIn("median", rule)

    def test_threshold(self):
        self.assertEqual(binarize(["0.4", "0.6"], 0.5)[0], [False, True])

    def test_garbage(self):
        with self.assertRaises(ValueError):
            binarize(["maybe", "0.2"])


class Audit(unittest.TestCase):
    def test_four_fifths_fail(self):
        a = audit(rows({"A": (500, 250), "B": (500, 150)}), Config(["g"], "d"))
        b = next(g for g in a.attributes[0].groups if g.name == "B")
        self.assertAlmostEqual(b.impact_ratio, 0.6)
        self.assertEqual(a.verdict, "FAIL")

    def test_small_sample_only_warns(self):
        a = audit(rows({"A": (20, 10), "B": (20, 6)}), Config(["g"], "d"))
        self.assertEqual(a.verdict, "WARN")

    def test_parity_passes(self):
        a = audit(rows({"A": (400, 200), "B": (400, 190)}), Config(["g"], "d"))
        self.assertEqual(a.verdict, "PASS")

    def test_tiny_and_unknown_groups_not_judged(self):
        data = rows({"A": (500, 250), "B": (500, 240), "C": (5, 0), "": (10, 0)})
        a = audit(data, Config(["g"], "d"))
        excluded = {g.name for g in a.attributes[0].groups if g.excluded}
        self.assertEqual(excluded, {"C", "(unknown)"})
        self.assertEqual(a.verdict, "PASS")

    def test_missing_column(self):
        with self.assertRaises(ValueError):
            audit(rows({"A": (2, 1)}), Config(["nope"], "d"))

    def test_sample_dataset_catches_planted_bias(self):
        cfg = Config(["gender", "race", "age_band"], "score", label="qualified", threshold=0.6)
        a = audit(load_csv(SAMPLE), cfg)
        failed = {(f.attribute, f.group) for f in a.findings if f.level == "fail"}
        self.assertEqual(failed, {("race", "Black"), ("age_band", "55+")})

    def test_intersections(self):
        cfg = Config(["gender", "race"], "score", intersections=True)
        a = audit(load_csv(SAMPLE), cfg)
        self.assertEqual([x.name for x in a.attributes], ["gender", "race", "gender × race"])


class Reports(unittest.TestCase):
    def setUp(self):
        self.a = audit(load_csv(SAMPLE), Config(["race"], "score", label="qualified"))

    def test_renderers(self):
        self.assertEqual(json.loads(to_json(self.a))["verdict"], self.a.verdict)
        self.assertIn("| Group |", to_markdown(self.a))
        self.assertIn("<svg", to_html(self.a))

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "r.html")
            code = main([SAMPLE, "--attrs", "race", "age_band", "--pred", "score",
                         "--threshold", "0.6", "--html", out, "--quiet"])
            self.assertEqual(code, 1)
            self.assertTrue(os.path.getsize(out) > 1000)
        self.assertEqual(main([SAMPLE, "--attrs", "nope", "--pred", "score", "--quiet"]), 2)


if __name__ == "__main__":
    unittest.main()
