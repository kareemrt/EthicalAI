"""Run with:  python -m unittest discover tests"""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from equitas import Settings, resolve_outcomes, run_audit
from equitas.cli import main
from equitas.stats import compare_rates, fisher_exact, two_proportion_z, wilson

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "hiring.csv"


def rows(spec):
    """spec: {group: (n, selected)} -> list of row dicts."""
    out = []
    for group, (n, k) in spec.items():
        out += [{"g": group, "y": "1" if i < k else "0"} for i in range(n)]
    return out


class Stats(unittest.TestCase):
    def test_wilson_bounds(self):
        lo, hi = wilson(50, 100)
        self.assertAlmostEqual(lo, 0.4038, places=3)
        self.assertAlmostEqual(hi, 0.5962, places=3)
        self.assertEqual(wilson(0, 0), (0.0, 0.0))
        self.assertGreater(wilson(0, 10)[1], 0)  # never a degenerate [0, 0]

    def test_fisher_known_value(self):
        # Classic "lady tasting tea" table: p = 0.4857
        self.assertAlmostEqual(fisher_exact(3, 1, 1, 3), 0.4857, places=3)

    def test_z_test(self):
        self.assertAlmostEqual(two_proportion_z(50, 100, 50, 100), 1.0)
        self.assertLess(two_proportion_z(80, 100, 40, 100), 0.001)

    def test_compare_switches_to_fisher_for_sparse_tables(self):
        self.assertAlmostEqual(compare_rates(3, 4, 1, 4), fisher_exact(3, 1, 1, 3))


class Outcomes(unittest.TestCase):
    def test_binary_words(self):
        sel, rule = resolve_outcomes(["Hired", "rejected", "YES", "0"])
        self.assertEqual(sel, [True, False, True, False])
        self.assertEqual(rule, "binary decision")

    def test_threshold(self):
        self.assertEqual(resolve_outcomes(["0.2", "0.7"], 0.5)[0], [False, True])

    def test_median_scoring_rate(self):
        sel, rule = resolve_outcomes(["1", "2", "3", "4", "5"])
        self.assertEqual(sel, [False, False, False, True, True])
        self.assertIn("median", rule)

    def test_garbage_raises(self):
        with self.assertRaises(ValueError):
            resolve_outcomes(["maybe", "2"])


class Audit(unittest.TestCase):
    def test_four_fifths_fail(self):
        a = run_audit(rows({"A": (200, 100), "B": (200, 60)}), "y", ["g"])
        b = next(g for g in a.dimensions[0].groups if g.name == "B")
        self.assertAlmostEqual(b.impact_ratio, 0.6)
        self.assertEqual(b.status, "fail")
        self.assertEqual(a.status, "fail")

    def test_practical_but_not_significant_is_warn(self):
        a = run_audit(rows({"A": (40, 20), "B": (40, 14)}), "y", ["g"])
        self.assertEqual(a.dimensions[0].groups[1].status, "warn")

    def test_parity_is_ok(self):
        a = run_audit(rows({"A": (300, 90), "B": (300, 88)}), "y", ["g"])
        self.assertEqual(a.status, "ok")

    def test_tiny_group_never_reference_or_fail(self):
        a = run_audit(rows({"A": (500, 200), "B": (500, 100), "C": (5, 5)}), "y", ["g"])
        d = a.dimensions[0]
        self.assertEqual(d.reference, "A")
        c = next(g for g in d.groups if g.name == "C")
        self.assertIn("small sample", c.notes)

    def test_missing_values_become_unknown(self):
        data = rows({"A": (100, 50), "": (100, 10)})
        g = next(g for g in run_audit(data, "y", ["g"]).dimensions[0].groups if "unknown" in g.name)
        self.assertNotEqual(g.status, "fail")

    def test_intersections(self):
        data = [{"x": x, "z": z, "y": "1"} for x in "ab" for z in "cd" for _ in range(40)]
        names = [d.name for d in run_audit(data, "y", ["x", "z"]).dimensions]
        self.assertEqual(names, ["x", "z", "x × z"])
        names = [d.name for d in run_audit(data, "y", ["x", "z"], settings=Settings(intersectional=False)).dimensions]
        self.assertEqual(names, ["x", "z"])

    def test_missing_column(self):
        with self.assertRaisesRegex(ValueError, "not found"):
            run_audit(rows({"A": (1, 1)}), "y", ["nope"])


class EndToEnd(unittest.TestCase):
    def test_example_catches_planted_bias(self):
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            t = Path(tmp)
            code = main([str(EXAMPLE), "-o", "advanced", "-a", "gender,race", "-l", "qualified",
                         "--json", str(t / "a.json"), "--html", str(t / "a.html"),
                         "--md", str(t / "a.md"), "--svg-dir", str(t / "img")])
            self.assertEqual(code, 1)
            data = json.loads((t / "a.json").read_text())
            status = {(d["name"], g["name"]): g["status"] for d in data["dimensions"] for g in d["groups"]}
            self.assertEqual(status[("race", "Black")], "fail")
            self.assertEqual(status[("gender × race", "Female · Black")], "fail")
            self.assertIn("<svg", (t / "a.html").read_text())
            self.assertIn("impact-race.svg", (t / "a.md").read_text())

    def test_bad_input_exit_code(self):
        with redirect_stdout(io.StringIO()), redirect_stdout(io.StringIO()):
            self.assertEqual(main(["does-not-exist.csv", "-o", "y", "-a", "g", "-q"]), 2)


if __name__ == "__main__":
    unittest.main()
