import contextlib
import io
import itertools
import random
import tempfile
import unittest
from pathlib import Path

from breathable import cli, model, solve

SCHOOL = Path(__file__).parent.parent / "examples" / "school"


def random_case(rng):
    rooms = [model.make_room(f"r{i}", rng.randint(0, 30), rng.randint(1, 8),
                             rng.randint(10, 90), air=rng.choice(list(model.AIR)),
                             weight=rng.choice([1, 2])) for i in range(4)]
    rooms.append(model.make_room("always used", 5, 5, 40))
    kits = [model.Kit(f"k{i}", rng.randint(50, 700), rng.randint(2, 9)) for i in range(2)]
    return rooms, solve.options(kits, 2), rng.randint(1, 40)


class Physics(unittest.TestCase):
    def test_matches_published_bedroom_model(self):
        """Stinson et al. 2024 (doi 10.1016/j.indenv.2024.100023): 33.4 m3 bedroom,
        penetration 0.7, settling 0.4/h, 167.5 ug/m3 outdoors, 352 m3/h cleaner."""
        def bedroom(ach):
            return model.Room("bedroom", 1, 1, 33.4, 0.7 * ach, ach + 0.4)
        for ach, published in ((0.1, 24), (0.2, 39), (0.5, 65), (1, 84)):
            self.assertAlmostEqual(167.5 * bedroom(ach).ratio(), published, delta=1)
        for ach, effectiveness in ((0.1, 0.95), (1, 0.88)):
            room = bedroom(ach)
            self.assertAlmostEqual(1 - room.ratio(352) / room.ratio(),
                                   effectiveness, delta=0.01)

    def test_defaults_match_measured_daycares(self):
        for air, measured in (("windows", 0.65), ("aircon", 0.47)):
            room = model.make_room("x", 1, 1, 50, air=air)
            self.assertAlmostEqual(room.ratio(), measured, delta=0.02)

    def test_a_measured_ratio_wins(self):
        room = model.make_room("x", 1, 1, 50, ratio=0.8, existing_cadr=300)
        self.assertAlmostEqual(room.ratio(), 0.8)


class Solver(unittest.TestCase):
    def test_both_goals_match_brute_force(self):
        rng = random.Random(1)
        for _ in range(60):
            rooms, choices, budget = random_case(rng)
            plans = [p for p in itertools.product(choices, repeat=len(rooms))
                     if sum(o.cost for o in p) <= budget]
            worst = lambda p: max(r.ratio(o.cadr) for r, o in zip(rooms, p) if r.dose())
            dose = lambda p: solve.total_dose(rooms, p)

            total = solve.least_total(rooms, choices, budget)
            self.assertLessEqual(total.cost, budget)
            self.assertAlmostEqual(dose(total.picks), min(map(dose, plans)))

            fair = solve.least_worst(rooms, choices, budget)
            self.assertLessEqual(fair.cost, budget)
            best = min(map(worst, plans))
            self.assertAlmostEqual(worst(fair.picks), best)
            self.assertAlmostEqual(
                dose(fair.picks), min(dose(p) for p in plans if worst(p) <= best + 1e-12))

    def test_curve_answers_smaller_budgets(self):
        rooms, choices, _ = random_case(random.Random(2))
        for budget, dose in solve.least_total(rooms, choices, 30).curve:
            again = solve.least_total(rooms, choices, budget)
            self.assertAlmostEqual(dose, solve.total_dose(rooms, again.picks))

    def test_empty_rooms_get_nothing(self):
        rooms = [model.make_room("empty", 0, 8, 20), model.make_room("used", 9, 8, 20)]
        choices = solve.options([model.Kit("k", 300, 1)], 2)
        for goal in solve.GOALS.values():
            self.assertEqual(goal(rooms, choices, 99).picks[0], solve.NOTHING)


class CommandLine(unittest.TestCase):
    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_school_example_writes_everything(self):
        with tempfile.TemporaryDirectory() as d:
            page = Path(d, "plan.html")
            code, out, _ = self.run_cli(SCHOOL / "rooms.csv", SCHOOL / "kits.csv",
                                        "-b", 600, "--html", page, "--svg", d)
            self.assertEqual(code, 0)
            self.assertIn("This plan avoids", out)
            self.assertIn("Nurse&#x27;s room", page.read_text(encoding="utf-8"))
            self.assertTrue(Path(d, "curve.svg").exists())

    def test_mistakes_name_the_line(self):
        with tempfile.TemporaryDirectory() as d:
            bad = Path(d, "rooms.csv")
            for cell in ("lots", "nan", "", "-3"):
                bad.write_text(f"room,people,hours,area_m2\nA,{cell},6,50\n")
                code, _, err = self.run_cli(bad, SCHOOL / "kits.csv", "-b", 600)
                self.assertEqual(code, 2)
                self.assertIn("line 2", err)


if __name__ == "__main__":
    unittest.main()
