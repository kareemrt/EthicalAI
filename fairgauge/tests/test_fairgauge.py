"""Run with:  python -m unittest discover -s tests"""

import contextlib
import io
import json
import os
import tempfile
import unittest

from fairgauge import metrics, report
from fairgauge.cli import main
from fairgauge.data import DataError, load
from fairgauge.stats import two_proportion_p, wilson

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "..", "examples", "hiring.csv")


def write_csv(text):
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8")
    fh.write(text)
    fh.close()
    return fh.name


def rows(group, n, selected):
    return "".join(f"{group},{'yes' if i < selected else 'no'}\n" for i in range(n))


class StatsTest(unittest.TestCase):
    def test_wilson_contains_point_estimate(self):
        lo, hi = wilson(30, 100)
        self.assertLess(lo, 0.30)
        self.assertGreater(hi, 0.30)

    def test_wilson_handles_edges(self):
        self.assertEqual(wilson(0, 0), (0.0, 0.0))
        self.assertEqual(wilson(0, 10)[0], 0.0)

    def test_p_value_equal_rates_is_one(self):
        self.assertAlmostEqual(two_proportion_p(50, 100, 50, 100), 1.0)

    def test_p_value_large_gap_is_small(self):
        self.assertLess(two_proportion_p(20, 200, 100, 200), 0.001)


class AuditTest(unittest.TestCase):
    def audit(self, text, **kw):
        return metrics.run(load(write_csv("g,ok\n" + text), ["g"], outcome="ok"), **kw)

    def test_four_fifths_rule(self):
        # A: 50/100 = 0.50, B: 30/100 = 0.30 -> ratio 0.60, clearly adverse.
        dim = self.audit(rows("A", 100, 50) + rows("B", 100, 30)).dimensions[0]
        b = next(g for g in dim.groups if g.name == "B")
        self.assertEqual(dim.reference, "A")
        self.assertAlmostEqual(b.impact_ratio, 0.6)
        self.assertEqual(b.status, metrics.ADVERSE)

    def test_small_noisy_gap_is_watch_not_adverse(self):
        # Ratio 0.5, but only 10 people each: could be chance.
        audit = self.audit(rows("A", 10, 4) + rows("B", 10, 2))
        self.assertEqual(audit.verdict, metrics.WATCH)

    def test_above_threshold_is_ok(self):
        audit = self.audit(rows("A", 100, 50) + rows("B", 100, 45))
        self.assertEqual(audit.verdict, metrics.OK)

    def test_tiny_groups_are_excluded_and_unknowns_counted(self):
        text = rows("A", 100, 50) + rows("B", 100, 50) + rows("C", 1, 0) + rows("", 5, 0)
        dim = self.audit(text).dimensions[0]
        self.assertEqual(dim.unknown, 5)
        self.assertEqual(next(g for g in dim.groups if g.name == "C").status, metrics.EXCLUDED)

    def test_score_mode_uses_median(self):
        path = write_csv("g,s\nA,1\nA,2\nB,3\nB,4\n")
        data = load(path, ["g"], score="s")
        self.assertEqual(data.threshold, 2.5)
        self.assertEqual([r.selected for r in data.records], [False, False, True, True])


class SampleTest(unittest.TestCase):
    """The bundled synthetic dataset has a deliberate bias the audit must catch."""

    def setUp(self):
        self.audit = metrics.run(load(SAMPLE, ["sex", "race"], outcome="advanced", label="qualified"))

    def test_catches_bias(self):
        self.assertEqual(self.audit.verdict, metrics.ADVERSE)

    def test_intersection_catches_what_single_axis_misses(self):
        sex, _, both = self.audit.dimensions
        female = next(g for g in sex.groups if g.name == "Female")
        self.assertEqual(female.status, metrics.OK)
        female_white = next(g for g in both.groups if g.name == "Female · White")
        self.assertEqual(female_white.status, metrics.ADVERSE)

    def test_every_renderer_runs(self):
        for render in (report.text, report.markdown, report.html, report.chart):
            self.assertTrue(render(self.audit))
        self.assertEqual(json.loads(report.to_json(self.audit))["verdict"], "adverse")


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue(), err.getvalue()

    def test_fail_on_gates_ci(self):
        base = (SAMPLE, "--by", "race", "--outcome", "advanced", "--format", "json")
        self.assertEqual(self.run_cli(*base)[0], 0)
        self.assertEqual(self.run_cli(*base, "--fail-on", "adverse")[0], 1)

    def test_missing_column_is_a_clear_error(self):
        code, _, err = self.run_cli(SAMPLE, "--by", "zodiac", "--outcome", "advanced")
        self.assertEqual(code, 2)
        self.assertIn("zodiac", err)

    def test_bad_outcome_value(self):
        with self.assertRaises(DataError):
            load(write_csv("g,ok\nA,maybe\n"), ["g"], outcome="ok")


if __name__ == "__main__":
    unittest.main()
