import json
import tempfile
import unittest
from pathlib import Path

from parity import audit, load_csv
from parity.cli import main
from parity.data import Record

ROOT = Path(__file__).resolve().parents[1]
HIRING = ROOT / "examples" / "hiring.csv"


def records(spec):
    """spec: {group: (n, selected)} -> list of Records for a single 'g' attribute."""
    out = []
    for group, (n, hits) in spec.items():
        out += [Record({"g": group}, i < hits) for i in range(n)]
    return out


class AuditTest(unittest.TestCase):
    def test_four_fifths_rule(self):
        report = audit(records({"A": (100, 50), "B": (100, 39), "C": (100, 41)}), ["g"])
        a = report.audits[0]
        self.assertEqual(a.reference, "A")
        ratios = {g.group: round(g.impact_ratio, 2) for g in a.groups}
        self.assertEqual(ratios, {"A": 1.0, "B": 0.78, "C": 0.82})
        self.assertEqual([g.group for g in a.flagged], ["B"])
        self.assertFalse(report.passed)

    def test_small_groups_are_reported_but_not_flagged_or_used_as_reference(self):
        report = audit(records({"A": (500, 250), "B": (480, 230), "tiny": (5, 5)}), ["g"], min_share=0.02)
        a = report.audits[0]
        self.assertEqual(a.reference, "A")
        tiny = next(g for g in a.groups if g.group == "tiny")
        self.assertEqual(a.status(tiny), "excluded")
        self.assertTrue(report.passed)

    def test_unknown_categories_are_counted(self):
        recs = records({"A": (10, 5)}) + [Record({"g": None}, True)] * 3
        self.assertEqual(audit(recs, ["g"]).audits[0].unknown, 3)

    def test_intersections_and_depth(self):
        recs, _ = load_csv(HIRING, ["sex", "race", "age_band"], outcome="advanced")
        names = [a.attribute for a in audit(recs, ["sex", "race", "age_band"]).audits]
        self.assertIn("sex × race", names)
        self.assertNotIn("sex × race × age_band", names)
        self.assertEqual(len(audit(recs, ["sex", "race"], depth=1).audits), 2)

    def test_error_rates_with_labels(self):
        recs = [Record({"g": "A"}, sel, lab) for sel, lab in [(1, 1), (1, 1), (0, 1), (1, 0), (0, 0)]]
        g = audit(recs, ["g"]).audits[0].groups[0]
        self.assertAlmostEqual(g.tpr, 2 / 3)
        self.assertAlmostEqual(g.fpr, 1 / 2)

    def test_example_data_finds_planted_age_bias(self):
        recs, _ = load_csv(HIRING, ["age_band"], outcome="advanced")
        a = audit(recs, ["age_band"]).audits[0]
        older = next(g for g in a.groups if g.group == "55+")
        self.assertEqual(a.status(older), "adverse")
        self.assertTrue(a.significant(older))

    def test_score_mode_uses_median(self):
        recs, mode = load_csv(HIRING, ["sex"], score="screen_score")
        self.assertEqual(mode, "score")
        self.assertAlmostEqual(sum(r.selected for r in recs) / len(recs), 0.5, delta=0.01)


class CliTest(unittest.TestCase):
    def test_strict_exit_code_and_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            html, js = Path(tmp, "r.html"), Path(tmp, "r.json")
            code = main([str(HIRING), "-g", "age_band", "-o", "advanced", "-q", "--strict",
                         "--html", str(html), "--json", str(js)])
            self.assertEqual(code, 1)
            self.assertIn("<svg", html.read_text())
            self.assertFalse(json.loads(js.read_text())["passed"])

    def test_missing_column_is_a_clean_error(self):
        self.assertEqual(main([str(HIRING), "-g", "nope", "-o", "advanced", "-q"]), 2)


if __name__ == "__main__":
    unittest.main()
