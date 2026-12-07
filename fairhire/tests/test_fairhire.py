"""Run with:  python -m unittest discover -s tests"""

import contextlib
import csv
import io
import json
import os
import tempfile
import unittest

from fairhire import InputError, Settings, load, run
from fairhire.__main__ import main
from fairhire.report import to_html, to_json, to_markdown, to_svg
from fairhire.stats import fisher_exact

HERE = os.path.dirname(__file__)
SAMPLE = os.path.join(HERE, "..", "examples", "applicants.csv")


def write_csv(rows: list[dict]) -> str:
    fh = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="")
    with fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return fh.name


def people(sex: str, race: str, selected: int, rejected: int) -> list[dict]:
    return [{"sex": sex, "race": race, "hired": "yes"}] * selected + \
           [{"sex": sex, "race": race, "hired": "no"}] * rejected


class FisherTest(unittest.TestCase):
    def test_matches_reference_values(self):
        # scipy.stats.fisher_exact([[8, 2], [1, 5]]) -> 0.034965...
        self.assertAlmostEqual(fisher_exact(8, 2, 1, 5), 0.0349650, places=6)
        self.assertAlmostEqual(fisher_exact(3, 1, 1, 3), 0.4857143, places=6)

    def test_identical_groups_are_not_significant(self):
        self.assertAlmostEqual(fisher_exact(10, 10, 10, 10), 1.0)

    def test_empty_row_is_safe(self):
        self.assertEqual(fisher_exact(0, 0, 4, 5), 1.0)


class AuditTest(unittest.TestCase):
    def audit(self, rows, **kw):
        return run(load(write_csv(rows), ["sex"], outcome="hired"), Settings(**kw))

    def test_impact_ratio_and_flag(self):
        rows = people("Male", "-", 60, 40) + people("Female", "-", 30, 70)
        (dim,) = self.audit(rows).dimensions
        male, female = dim.groups
        self.assertEqual((male.category, male.status), ("Male", "reference"))
        self.assertAlmostEqual(female.impact_ratio, 0.5)
        self.assertEqual(female.status, "flag")

    def test_small_gap_with_small_sample_is_watch_not_flag(self):
        rows = people("Male", "-", 6, 4) + people("Female", "-", 4, 6)
        female = self.audit(rows).dimensions[0].groups[1]
        self.assertLess(female.impact_ratio, 0.8)
        self.assertEqual(female.status, "watch")

    def test_tiny_categories_are_excluded(self):
        rows = people("Male", "-", 50, 50) + people("Female", "-", 50, 50) + people("X", "-", 1, 0)
        groups = {g.category: g for g in self.audit(rows).dimensions[0].groups}
        self.assertEqual(groups["X"].status, "excluded")
        self.assertIsNone(groups["X"].impact_ratio)
        self.assertNotEqual(groups["X"].status, "reference")

    def test_unknowns_are_counted_not_rated(self):
        rows = people("Male", "-", 5, 5) + people("Prefer not to say", "-", 3, 0) + people("", "-", 1, 1)
        dim = self.audit(rows).dimensions[0]
        self.assertEqual(dim.unknown, 5)
        self.assertEqual([g.category for g in dim.groups], ["Male"])

    def test_bad_outcome_value_reports_line(self):
        with self.assertRaisesRegex(InputError, "line 3"):
            load(write_csv([{"sex": "M", "hired": "1"}, {"sex": "F", "hired": "maybe"}]), ["sex"], outcome="hired")

    def test_missing_column(self):
        with self.assertRaisesRegex(InputError, "missing column"):
            load(write_csv([{"sex": "M", "hired": "1"}]), ["race"], outcome="hired")


class SampleDataTest(unittest.TestCase):
    """The bundled sample has a planted bias against women and Black applicants."""

    def test_planted_bias_is_found(self):
        audit = run(load(SAMPLE, ["sex", "race"], outcome="selected"))
        flagged = {(d, g.category) for d, g in audit.flags}
        self.assertIn(("sex", "Female"), flagged)
        self.assertIn(("race", "Black or African American"), flagged)
        self.assertNotIn(("race", "White"), flagged)
        self.assertEqual([d.name for d in audit.dimensions], ["sex", "race", "sex × race"])

    def test_scoring_mode_uses_median(self):
        ds = load(SAMPLE, ["sex"], score="score")
        share = sum(r.positive for r in ds.records) / len(ds.records)
        self.assertAlmostEqual(share, 0.5, delta=0.01)

    def test_renderers(self):
        audit = run(load(SAMPLE, ["sex", "race"], outcome="selected"))
        self.assertIn("| Female |", to_markdown(audit))
        self.assertTrue(to_html(audit).startswith("<!doctype html>"))
        self.assertEqual(json.loads(to_json(audit))["applicants"], 2400)
        self.assertIn("<svg", to_svg(audit.dimensions[0], standalone=True))

    def test_cli_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([SAMPLE, "--outcome", "selected"]), 1)
            self.assertEqual(main([SAMPLE, "--outcome", "nope"]), 2)
            fair = write_csv(people("Male", "-", 50, 50) + people("Female", "-", 50, 50))
            self.assertEqual(main([fair, "--outcome", "hired", "--groups", "sex"]), 0)


if __name__ == "__main__":
    unittest.main()
