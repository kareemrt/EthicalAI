import contextlib
import io
import itertools
import json
import random
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from coolreach import report
from coolreach.cli import main
from coolreach.model import Area, InputError, Site, load_areas, load_sites, reach_table, walk_metres
from coolreach.solve import GOALS, _Scorer, solve

PHOENIX = Path(__file__).parent.parent / "examples" / "phoenix"


def random_case(seed):
    """A made-up town small enough to try every possible plan."""
    rng = random.Random(seed)
    spot = lambda: (33 + rng.random() / 20, -112 + rng.random() / 20)
    areas = [Area(str(i), rng.choice("ABC"), *spot(), rng.randint(0, 90)) for i in range(30)]
    sites = [Site(str(i), f"S{i}", *spot(), i < 2) for i in range(12)]
    return areas, sites, reach_table(areas, sites, 1200, 1.3)


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Distance(unittest.TestCase):
    def test_one_degree_of_latitude(self):
        a, b = Site("a", "", 33, -112, True), Site("b", "", 34, -112, True)
        self.assertAlmostEqual(walk_metres(a, b, 1), 111_195, delta=1)
        self.assertAlmostEqual(walk_metres(a, b, 1.3), 144_553, delta=1)


class Solver(unittest.TestCase):
    def test_against_every_possible_plan(self):
        """The promised share of the best plan must hold when the best plan is known."""
        for seed, goal in itertools.product(range(40), GOALS):
            areas, sites, reach = random_case(seed)
            plan, scorer = solve(areas, sites, reach, 3, goal), _Scorer(areas, goal)
            base = scorer.score(plan.before)
            options = [i for i, s in enumerate(sites) if not s.open]
            best = max(scorer.score(plan.before.union(*(reach[i] for i in c))) - base
                       for c in itertools.combinations(options, 3))
            got = scorer.score(plan.after) - base
            self.assertLessEqual(got, best + 1e-6)
            self.assertGreaterEqual(got, plan.certainty * best - 1e-6)
            self.assertGreaterEqual(got, (1 - 1 / 2.718281828) * best - 1e-6)

    def test_swap_repairs_a_greedy_mistake(self):
        # Greedy takes the middle site (4 people) first and ends on 5; the two outer sites reach 6.
        areas = [Area(str(i), "A", 0, 0, 1) for i in range(6)]
        sites = [Site(n, n, 0, 0, False) for n in ("middle", "left", "right")]
        reach = [frozenset({1, 2, 3, 4}), frozenset({0, 1, 2}), frozenset({3, 4, 5})]
        plan = solve(areas, sites, reach, 2)
        self.assertEqual(sorted(plan.chosen), [1, 2])
        self.assertEqual((plan.steps, plan.certainty), ([3, 3], 1.0))

    def test_fair_goal_helps_the_unserved_group(self):
        areas = [Area("a", "served", 0, 0, 100), Area("b", "served", 0, 0, 60), Area("c", "unserved", 0, 0, 50)]
        sites = [Site("open", "", 0, 0, True), Site("x", "", 0, 0, False), Site("y", "", 0, 0, False)]
        reach = [frozenset({0}), frozenset({1}), frozenset({2})]
        self.assertEqual(solve(areas, sites, reach, 1, "most").chosen, [1])
        self.assertEqual(solve(areas, sites, reach, 1, "fair").chosen, [2])

    def test_useless_sites_are_not_proposed(self):
        areas, sites = [Area("a", "A", 0, 0, 5)], [Site("far", "", 50, 0, False)]
        plan = solve(areas, sites, reach_table(areas, sites, 800, 1.3), 3)
        self.assertEqual((plan.chosen, plan.certainty), ([], 1.0))


class Inputs(unittest.TestCase):
    def check(self, load, text, message):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "in.csv")
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(InputError, message):
                load(path)

    def test_bad_files_get_clear_messages(self):
        head = "id,group,lat,lon,people\n"
        self.check(load_areas, "id,lat,lon\n", "missing column.*group, people")
        self.check(load_areas, head, "no rows")
        self.check(load_areas, head + "1,A,95,0,5\n", "line 2: lat 95.0 is outside")
        self.check(load_areas, head + "1,A,0,0,nan\n", "not a number")
        self.check(load_areas, head + "1,A,0,0\n", "not a number")
        self.check(load_areas, head + "1,A,0,0,-5\n", "negative")
        self.check(load_areas, head + "1,A,0,0,5\n1,A,0,0,5\n", "line 3: id '1' is empty or repeated")
        self.check(load_sites, "id,name,lat,lon,open\n1,X,0,0,maybe\n", "must be yes or no")


class Outputs(unittest.TestCase):
    def test_phoenix_end_to_end(self):
        files = PHOENIX / "areas.csv", PHOENIX / "sites.csv"
        with tempfile.TemporaryDirectory() as folder:
            code, out, _ = run(*files, "-k", 10, "--json", "--html", Path(folder, "r.html"), "--svg", folder)
            page = Path(folder, "r.html").read_text(encoding="utf-8")
            for name in ("map.svg", "groups.svg"):
                ET.parse(Path(folder, name))
        s = json.loads(out)
        self.assertEqual((code, len(s["new_sites"])), (0, 10))
        self.assertEqual(s["reached_after"] - s["reached_before"], sum(p["newly_reached"] for p in s["new_sites"]))
        self.assertEqual(s["people"], sum(g["people"] for g in s["groups"]))
        self.assertGreater(s["certainty"], 0.95)
        self.assertNotIn("http://", page.replace("http://www.w3.org/2000/svg", ""))  # nothing is loaded from elsewhere

    def test_names_are_escaped(self):
        areas = [Area("a", "<b>A</b>", 0, 0, 5)]
        sites = [Site("s", "<script>x</script>", 0, 0, False)]
        plan = solve(areas, sites, reach_table(areas, sites, 800, 1.3), 1)
        page = report.html_page(areas, sites, plan, report.summarise(areas, sites, plan, "most", 800, 1.3))
        self.assertNotIn("<script>", page)
        self.assertNotIn("<b>", page)

    def test_audit_only_and_errors(self):
        code, out, _ = run(PHOENIX / "areas.csv", PHOENIX / "sites.csv", "-k", 0)
        self.assertEqual(code, 0)
        self.assertNotIn("Open next", out)
        code, _, err = run("nope.csv", "nope.csv")
        self.assertEqual(code, 2)
        self.assertIn("nope.csv", err)


if __name__ == "__main__":
    unittest.main()
