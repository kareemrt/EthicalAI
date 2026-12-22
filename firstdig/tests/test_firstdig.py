"""Run with: python3 -m unittest discover tests"""

import contextlib
import csv
import importlib.util
import io
import random
import tempfile
import unittest
from pathlib import Path
from xml.dom import minidom

from firstdig import charts
from firstdig.__main__ import main
from firstdig.lines import load
from firstdig.model import Model
from firstdig.plan import by_group, plan
from firstdig.replay import Month, calibration, gains, hit_rates, missed_below, replay

HEADER = ["id", "status", "verified_on", "lat", "lon", "built", "ward"]


def town(seed=1, dug=900, unknown=300):
    """A made-up town: 1940s houses in the west have bad pipes, and so does little else."""
    rng, rows = random.Random(seed), []
    for i in range(dug + unknown):
        west, built = rng.random() < 0.5, rng.choice([1925, 1942, 1965, 1990])
        chance = 0.7 if west and built == 1942 else 0.05
        status = "galvanized" if rng.random() < chance else "non-lead"
        day = f"2025-{1 + i * 6 // dug:02}-15"
        rows.append([f"L{i:04}", status if i < dug else "unknown", day if i < dug else "",
                     40 + rng.random() * 0.02, -80 + (0 if west else 0.05) + rng.random() * 0.02,
                     built, "West" if west else "East"])
    return rows


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def write(self, rows, header=HEADER):
        path = self.folder / "lines.csv"
        with open(path, "w", newline="") as f:
            csv.writer(f).writerows([header, *rows])
        return path

    def town(self, **options):
        return load(self.write(town(**options)), ["built"], ["ward"])


class Loading(Case):
    def test_only_named_columns_become_clues(self):
        lines = load(self.write([["a", "Lead", "2025-01-02", "", "", "1942", "West"]]), ["built"])
        self.assertEqual(lines[0].clues, ["built 1940-1944"])
        self.assertEqual((lines[0].found, lines[0].year), (1, 1942))

    def test_gaps_are_kept_as_clues_not_guessed(self):
        lines = load(self.write([["a", "unknown", "", "x", "nan", "", ""]]), ["built"], ["ward"])
        self.assertEqual(lines[0].clues, ["built not recorded", "ward not recorded"])
        self.assertIsNone(lines[0].lat)

    def test_bad_input_is_refused(self):
        row = ["a", "lead", "", "", "", "", ""]
        with self.assertRaisesRegex(ValueError, "row 2: status 'copper'"):
            load(self.write([["a", "copper", "", "", "", "", ""]]))
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            load(self.write([row, row]))
        with self.assertRaisesRegex(ValueError, "missing column.*zip"):
            load(self.write([row]), kinds=["zip"])


class Learning(Case):
    def test_finds_the_pattern_and_can_explain_it(self):
        lines = self.town()
        model = Model([l for l in lines if l.found is not None])
        risky = next(l for l in lines if l.year == 1942 and l.row["ward"] == "West")
        safe = next(l for l in lines if l.year == 1990 and l.row["ward"] == "East")
        self.assertGreater(model.chance(risky), 4 * model.chance(safe))
        self.assertIn("built 1940-1944", model.reasons(risky))

    def test_average_estimate_matches_what_was_found(self):
        lines = [l for l in self.town() if l.found is not None]
        model = Model(lines)
        self.assertAlmostEqual(sum(map(model.chance, lines)), sum(l.found for l in lines), delta=1)

    def test_needs_both_outcomes(self):
        with self.assertRaisesRegex(ValueError, "both kinds"):
            Model([l for l in self.town() if l.found == 0])


class Replaying(Case):
    def test_beats_oldest_first_when_age_misleads(self):
        rates = hit_rates(replay(self.town()))
        self.assertGreater(rates["model"], 1.5 * rates["average"])
        self.assertGreater(rates["model"], rates["oldest"])

    def test_never_trains_on_the_future(self):
        rows = town()
        before = replay(load(self.write(rows), ["built"], ["ward"]))
        for row in rows:  # flip every outcome in the last month
            if row[2].startswith("2025-06"):
                row[1] = "lead" if row[1] == "non-lead" else "non-lead"
        after = replay(load(self.write(rows), ["built"], ["ward"]))
        self.assertEqual([m.chances for m in before[:-1]], [m.chances for m in after[:-1]])
        self.assertEqual([p for p, _ in before[-1].chances], [p for p, _ in after[-1].chances])

    def test_arithmetic_on_a_hand_checked_month(self):
        months = [Month("2025-01", [1, 1, 0, 0], [0, 1, 0, 1], [(0.9, 1), (0.04, 1), (0.04, 0), (0.02, 0)])]
        self.assertEqual(hit_rates(months, 0.5), {"model": 1.0, "oldest": 0.5, "average": 0.5})
        self.assertEqual(gains(months, 4)["model"], [0, 0.5, 1, 1, 1])
        self.assertEqual(missed_below(months), (1, 2))
        self.assertEqual([row[2] for row in calibration(months)], [3, 1])

    def test_too_little_history(self):
        with self.assertRaisesRegex(ValueError, "not enough dated digs"):
            replay(self.town(dug=60))


class Planning(Case):
    def test_budget_and_random_checks(self):
        chosen, scored = plan(self.town(), 50, check_share=0.2)
        self.assertEqual(len({d.line.id for d in chosen}), 50)
        checks = [at for at, d in enumerate(chosen) if d.why == "random check"]
        self.assertEqual(len(checks), 10)
        self.assertLess(checks[4], 25)  # spread through the list, not left to the end
        self.assertTrue(all(d.line.found is None for d in scored))

    def test_same_seed_same_plan(self):
        ids = lambda seed: [d.line.id for d in plan(self.town(), 50, seed=seed)[0]]
        self.assertEqual(ids(3), ids(3))
        self.assertNotEqual(ids(3), ids(4))

    def test_extremes(self):
        lines = self.town()
        self.assertEqual(len(plan(lines, 9999)[0]), 300)
        self.assertEqual({d.why for d in plan(lines, 20, check_share=1)[0]}, {"random check"})
        self.assertNotIn("random check", {d.why for d in plan(lines, 20, check_share=0)[0]})
        with self.assertRaises(ValueError):
            plan(lines, 0)

    def test_lines_far_from_any_dig_are_flagged(self):
        rows = town() + [["FAR", "unknown", "", 40.5, -80.5, 1942, "North"]]
        chosen, scored = plan(load(self.write(rows), ["built"], ["ward"]), 50)
        self.assertEqual(next(d for d in scored if d.line.id == "FAR").nearby, 0)
        table = by_group(chosen, scored, "ward")
        self.assertEqual(next(row for row in table if row[0] == "North")[4], 1)
        self.assertAlmostEqual(sum(row[2] for row in table), 1)
        self.assertAlmostEqual(sum(row[3] for row in table), 1)


class EndToEnd(Case):
    def run_cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            main([str(a) for a in args])
        return out.getvalue()

    def test_commands_and_files(self):
        path, clues = self.write(town()), ("--years", "built", "--kinds", "ward")
        chart, dig_map, digs = (self.folder / n for n in ("gains.svg", "map.svg", "digs.csv"))
        self.assertIn("Lift over the average dig", self.run_cli("replay", path, *clues, "--chart", chart))
        text = self.run_cli("plan", path, *clues, "--digs", 40, "--group", "ward", "--out", digs, "--map", dig_map)
        self.assertIn("40 digs planned, 4 of them random checks", text)
        self.assertEqual(len(digs.read_text().splitlines()), 41)
        for svg in (chart, dig_map):
            minidom.parse(str(svg))

    def test_errors_are_one_line(self):
        with self.assertRaisesRegex(SystemExit, "firstdig: .*nope.csv"):
            self.run_cli("plan", "nope.csv", "--digs", 5)

    def test_map_without_coordinates(self):
        self.assertEqual(charts.city_map([], "Empty"), "")


class NorfolkExample(unittest.TestCase):
    def test_untrustworthy_labels_are_dropped(self):
        path = Path(__file__).parent.parent / "examples" / "norfolk.py"
        spec = importlib.util.spec_from_file_location("norfolk", path)
        norfolk = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(norfolk)
        dug = {"inventoryid": "A", "custmaterial": "Non-Lead",
               "custverifmethod": "Mechanical excavation at one location"}
        self.assertEqual(norfolk.convert(dug)[:2], ["A", "non-lead"])
        self.assertIsNone(norfolk.convert({**dug, "custverifmethod": ""}))
        self.assertIsNone(norfolk.convert({**dug, "custreplacedate": "2026-07-07"}))
        self.assertEqual(norfolk.convert({"inventoryid": "B", "custmaterial": "Unknown"})[1], "unknown")


if __name__ == "__main__":
    unittest.main()
