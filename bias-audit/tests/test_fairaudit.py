"""Run with:  python -m unittest discover -s tests"""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fairaudit import audit, load_csv  # noqa: E402
from fairaudit.cli import main  # noqa: E402
from fairaudit.metrics import EXCLUDED, FAIL, PASS, WARN, _p_value  # noqa: E402
from fairaudit.report import RENDERERS  # noqa: E402


def rec(group, selected, label=None):
    return {"groups": {"g": group}, "selected": selected, "label": label}


def make(spec):
    """spec: {group: (n, selected)} -> records"""
    out = []
    for g, (n, s) in spec.items():
        out += [rec(g, i < s) for i in range(n)]
    return out


class Metrics(unittest.TestCase):
    def test_impact_ratio_against_most_selected(self):
        [a] = audit(make({"A": (100, 50), "B": (100, 25)}), ["g"])
        by = {g.group: g for g in a.groups}
        self.assertEqual(a.reference, "A")
        self.assertAlmostEqual(by["B"].impact_ratio, 0.5)
        self.assertEqual(by["B"].status, FAIL)
        self.assertEqual(by["A"].status, PASS)

    def test_small_gap_passes(self):
        [a] = audit(make({"A": (200, 100), "B": (200, 90)}), ["g"])
        self.assertEqual(a.status, PASS)

    def test_low_ratio_but_tiny_sample_is_review_not_fail(self):
        [a] = audit(make({"A": (400, 200), "B": (12, 4)}), ["g"])
        self.assertEqual({g.group: g for g in a.groups}["B"].status, WARN)

    def test_small_category_excluded(self):
        [a] = audit(make({"A": (990, 500), "B": (10, 0)}), ["g"])
        self.assertEqual({g.group: g for g in a.groups}["B"].status, EXCLUDED)
        self.assertEqual(a.status, PASS)

    def test_equal_opportunity_gap(self):
        recs = ([rec("A", True, True)] * 90 + [rec("A", False, True)] * 10
                + [rec("A", False, False)] * 100
                + [rec("B", True, True)] * 60 + [rec("B", False, True)] * 40
                + [rec("B", True, False)] * 30 + [rec("B", False, False)] * 70)
        [a] = audit(recs, ["g"])
        b = {g.group: g for g in a.groups}["B"]
        self.assertGreater(b.impact_ratio, 0.8)   # passes four-fifths...
        self.assertEqual(b.status, WARN)          # ...but qualified people lose out
        self.assertAlmostEqual(b.tpr, 0.6)

    def test_intersection_added(self):
        recs = [{"groups": {"x": "a", "y": "b"}, "selected": True, "label": None}] * 5
        audits = audit(recs, ["x", "y"])
        self.assertEqual([a.attribute for a in audits], ["x", "y", "x × y"])

    def test_p_value_bounds(self):
        self.assertAlmostEqual(_p_value(50, 100, 50, 100), 1.0)
        self.assertLess(_p_value(80, 100, 20, 100), 1e-6)


class EndToEnd(unittest.TestCase):
    CSV = ROOT / "examples" / "hiring.csv"

    def test_example_finds_injected_bias_only(self):
        recs = load_csv(self.CSV, ["sex", "race"], outcome="advanced", label="qualified")
        audits = {a.attribute: a for a in audit(recs, ["sex", "race"])}
        race = {g.group: g.status for g in audits["race"].groups}
        self.assertEqual(race["Black"], FAIL)
        self.assertEqual(race["White"], PASS)
        self.assertEqual(race["Asian"], PASS)

    def test_score_mode(self):
        recs = load_csv(self.CSV, ["sex"], score="score")
        share = sum(r["selected"] for r in recs) / len(recs)
        self.assertAlmostEqual(share, 0.5, delta=0.02)

    def test_cli_writes_all_formats_and_exit_code(self):
        with tempfile.TemporaryDirectory() as d:
            outs = [str(Path(d) / f"r.{e}") for e in ("html", "md", "json", "txt")]
            code = main([str(self.CSV), "-g", "sex", "race", "-o", "advanced",
                         "-l", "qualified", "--out", *outs])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(Path(outs[2]).read_text())["status"], FAIL)
            self.assertIn("<svg", Path(outs[0]).read_text())

    def test_renderers_escape_html(self):
        recs = make({"<script>": (100, 50), "B": (100, 50)})
        html = RENDERERS["html"](audit(recs, ["g"]))
        self.assertNotIn("<script>", html)


if __name__ == "__main__":
    unittest.main()
