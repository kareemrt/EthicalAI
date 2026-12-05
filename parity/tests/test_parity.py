"""Run with:  python -m unittest discover tests"""

import csv
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from parity import audit_attribute, fisher_exact, run, wilson
from parity.__main__ import main
from parity.report import to_html, to_json, to_markdown, to_svg, to_text


def rows(spec):
    """spec: {(group, selected): count} -> list of row dicts."""
    out = []
    for (group, hit), count in spec.items():
        out += [{"group": group, "hired": "yes" if hit else "no"}] * count
    return out


class TestStats(unittest.TestCase):
    def test_fisher_matches_reference_values(self):  # values from scipy.stats.fisher_exact
        self.assertAlmostEqual(fisher_exact(8, 2, 1, 5), 0.034965, places=5)
        self.assertAlmostEqual(fisher_exact(3, 1, 1, 3), 0.485714, places=5)
        self.assertAlmostEqual(fisher_exact(10, 10, 10, 10), 1.0, places=6)

    def test_fisher_degenerate_tables(self):
        self.assertEqual(fisher_exact(0, 0, 0, 0), 1.0)
        self.assertEqual(fisher_exact(5, 0, 5, 0), 1.0)

    def test_wilson_interval(self):
        lo, hi = wilson(50, 100)
        self.assertAlmostEqual(lo, 0.4038, places=3)
        self.assertAlmostEqual(hi, 0.5962, places=3)
        self.assertEqual(wilson(0, 0), (0.0, 0.0))
        self.assertEqual(wilson(0, 10)[0], 0.0)


class TestAudit(unittest.TestCase):
    def test_four_fifths_and_significance(self):
        data = rows({("A", 1): 300, ("A", 0): 700, ("B", 1): 150, ("B", 0): 850})
        a = run(data, "hired", ["group"]).audits[0]
        b = next(g for g in a.groups if g.name == "B")
        self.assertEqual(a.reference, "A")
        self.assertAlmostEqual(b.impact_ratio, 0.5)
        self.assertEqual(b.status, "adverse")

    def test_small_gap_is_review_not_adverse(self):
        data = rows({("A", 1): 6, ("A", 0): 4, ("B", 1): 4, ("B", 0): 6})
        b = run(data, "hired", ["group"], min_share=0).audits[0].groups[1]
        self.assertLess(b.impact_ratio, 0.8)
        self.assertEqual(b.status, "review")

    def test_within_threshold_passes(self):
        data = rows({("A", 1): 50, ("A", 0): 50, ("B", 1): 45, ("B", 0): 55})
        self.assertEqual(run(data, "hired", ["group"]).audits[0].groups[1].status, "pass")

    def test_unknown_and_tiny_groups_are_excluded_not_reference(self):
        data = rows({("A", 1): 40, ("A", 0): 60, ("", 1): 10, ("Tiny", 1): 1})
        groups = {g.name: g for g in run(data, "hired", ["group"]).audits[0].groups}
        self.assertEqual(groups["(unknown)"].status, "excluded")
        self.assertEqual(groups["Tiny"].status, "excluded")
        self.assertEqual(groups["A"].status, "reference")

    def test_score_mode_uses_median(self):
        data = [{"g": "A", "s": str(v)} for v in (5, 6, 7, 8)] + \
               [{"g": "B", "s": str(v)} for v in (1, 2, 3, 4)]
        r = run(data, "s", ["g"], score=True)
        self.assertEqual(r.cutoff, 4.5)
        rates = {g.name: g.rate for g in r.audits[0].groups}
        self.assertEqual(rates, {"A": 1.0, "B": 0.0})

    def test_intersection_and_dropped_rows(self):
        data = [{"sex": s, "race": r, "hired": h}
                for s in "MF" for r in "XY" for h in ("yes", "no")] * 5
        data.append({"sex": "M", "race": "X", "hired": "maybe"})
        r = run(data, "hired", ["sex", "race"], intersect=True)
        self.assertEqual(r.dropped, 1)
        self.assertEqual([a.attribute for a in r.audits], ["sex", "race", "sex × race"])
        self.assertEqual(len(r.audits[2].groups), 4)

    def test_bad_columns_raise(self):
        with self.assertRaises(ValueError):
            run([{"a": "1"}], "hired", ["a"])

    def test_audit_attribute_direct(self):
        a = audit_attribute("g", ["x", "x", "y", "y"], [True, True, True, False], min_share=0)
        self.assertEqual(a.reference, "x")


class TestReportsAndCli(unittest.TestCase):
    def setUp(self):
        self.report = run(rows({("A", 1): 30, ("A", 0): 70, ("B", 1): 10, ("B", 0): 90}),
                          "hired", ["group"], source="t.csv")

    def test_renderers(self):
        self.assertIn("adverse", to_text(self.report, color=False))
        self.assertIn("| B |", to_markdown(self.report))
        self.assertEqual(json.loads(to_json(self.report))["rows"], 200)
        self.assertTrue(to_svg(self.report.audits[0]).startswith("<svg"))
        self.assertIn("<!doctype html>", to_html(self.report))

    def test_cli_strict_exit_code_and_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "d.csv")
            with open(path, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["group", "hired"])
                w.writeheader()
                w.writerows(rows({("A", 1): 30, ("A", 0): 70, ("B", 1): 10, ("B", 0): 90}))
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertEqual(main([path, "-o", "hired", "-b", "group"]), 0)
                self.assertEqual(main([path, "-o", "hired", "-b", "group", "--strict", "-q",
                                       "--html", f"{tmp}/r.html", "--svg", f"{tmp}/svg"]), 1)
                self.assertEqual(main([path, "-o", "nope", "-b", "group"]), 2)
            self.assertTrue(os.path.exists(f"{tmp}/r.html"))
            self.assertTrue(os.path.exists(f"{tmp}/svg/group.svg"))


if __name__ == "__main__":
    unittest.main()
