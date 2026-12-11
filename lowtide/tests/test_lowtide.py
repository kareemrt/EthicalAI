import contextlib
import io
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from lowtide.cli import main, number
from lowtide.footprint import Footprint, Workload
from lowtide.render import footprint_card, plan_svg, plan_text
from lowtide.schedule import Slot, plan
from lowtide.sources import read_csv

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)
EXAMPLE = os.path.join(os.path.dirname(__file__), "..", "examples", "gb_forecast.csv")


def series(values, minutes=60):
    return [Slot(T0 + timedelta(minutes=minutes * i), v) for i, v in enumerate(values)]


class FootprintTest(unittest.TestCase):
    def test_hours_based_energy_and_carbon(self):
        # 8 GPUs × 10 h × 700 W × 0.8 draw × 1.2 PUE = 53.76 kWh
        fp = Footprint(Workload("h100", count=8, hours=10), intensity=500, grid="x")
        self.assertAlmostEqual(fp.kwh, 53.76)
        self.assertAlmostEqual(fp.kg_co2e, 26.88)
        self.assertAlmostEqual(fp.water_l, 53.76 * 1.8)

    def test_flops_based_gpu_hours(self):
        # 6 · 1e9 · 1e12 FLOPs / (989e12 · 0.4) / 3600 s
        w = Workload("h100", params=1e9, tokens=1e12)
        self.assertAlmostEqual(w.gpu_hours, 6e21 / (989e12 * 0.4) / 3600)
        self.assertAlmostEqual(Workload("h100", params=1e9, tokens=1e12, mode="infer",
                                        mfu=0.4).gpu_hours, w.gpu_hours / 3)

    def test_validation(self):
        for bad in ({"gpu": "nope", "hours": 1}, {"hours": None}, {"hours": 1, "pue": 0.9},
                    {"hours": 1, "draw": 1.5}, {"hours": 1, "count": 0}):
            with self.assertRaises(ValueError):
                Workload(**bad)

    def test_card_is_markdown_table(self):
        card = footprint_card(Footprint(Workload(hours=1), 100, "test"))
        self.assertIn("| Emissions |", card)

    def test_number_suffixes(self):
        self.assertEqual(number("7B"), 7e9)
        self.assertEqual(number("1.5t"), 1.5e12)
        self.assertEqual(number("2,000"), 2000)


class ScheduleTest(unittest.TestCase):
    def test_finds_cleanest_contiguous_window(self):
        p = plan(series([9, 9, 5, 1, 2, 9, 0, 9]), duration_h=2)
        self.assertEqual(p.chosen, [3, 4])
        self.assertEqual(p.baseline, [0, 1])
        self.assertAlmostEqual(p.saving, 1 - 1.5 / 9)

    def test_interruptible_picks_cleanest_slots(self):
        p = plan(series([9, 9, 5, 1, 2, 9, 0, 9]), duration_h=2, interruptible=True)
        self.assertEqual(p.chosen, [3, 6])
        self.assertEqual(len(p.runs()), 2)

    def test_deadline_limits_search(self):
        p = plan(series([5, 4, 3, 9, 0, 0]), duration_h=1, deadline_h=3)
        self.assertEqual(p.chosen, [2])
        with self.assertRaises(ValueError):
            plan(series([1, 2, 3]), duration_h=4)

    def test_half_hour_slots_round_up(self):
        p = plan(series([3, 3, 1, 1, 1, 3], minutes=30), duration_h=1.2)
        self.assertEqual(p.chosen, [2, 3, 4])
        self.assertEqual(p.end - p.start, timedelta(minutes=90))

    def test_renderers(self):
        p = plan(series([5, 4, 3, 9, 0, 0]), duration_h=2)
        self.assertIn("cleaner", plan_text(p, "test", kwh=100))
        self.assertTrue(plan_svg(p).startswith("<svg"))


class SourcesTest(unittest.TestCase):
    def test_example_csv(self):
        slots = read_csv(EXAMPLE)
        self.assertGreater(len(slots), 90)
        self.assertTrue(all(s.start.tzinfo for s in slots))

    def test_headerless_extra_columns(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as f:
            f.write("2026-01-01 00:00,GB,120\n2026-01-01 01:00,GB,80\n")
        try:
            self.assertEqual([s.g for s in read_csv(f.name)], [120, 80])
        finally:
            os.unlink(f.name)


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            main(list(args))
        return out.getvalue()

    def test_estimate_and_schedule(self):
        self.assertIn("kg CO2e", self.run_cli("estimate", "--hours", "5", "--compare"))
        self.assertIn('"kwh"', self.run_cli("estimate", "--hours", "5", "--format", "json"))
        out = self.run_cli("schedule", "--csv", EXAMPLE, "--hours", "4", "-n", "8")
        self.assertIn("Saves", out)

    def test_errors_exit_cleanly(self):
        with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
            main(["schedule", "--csv", EXAMPLE, "--duration", "999"])


if __name__ == "__main__":
    unittest.main()
