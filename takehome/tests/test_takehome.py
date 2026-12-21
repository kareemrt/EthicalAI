import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
from pathlib import Path

from takehome import analysis, cli, pool, sample, trips
from takehome.trips import Trip

T0 = datetime(2026, 9, 7, 9, 0)


def trip(start_min, minutes, pay, miles=0.0, tips=0.0, fare=None):
    s = T0 + timedelta(minutes=start_min)
    return Trip(s, s + timedelta(minutes=minutes), pay, tips, miles, fare)


class Sessions(unittest.TestCase):
    def test_gap_splits_sessions(self):
        ts = [trip(0, 10, 5), trip(20, 10, 5), trip(200, 10, 5)]
        self.assertEqual([len(s.trips) for s in trips.sessionize(ts, 45)], [2, 1])

    def test_waiting_is_gap_inside_session(self):
        (s,) = trips.sessionize([trip(0, 10, 5), trip(25, 15, 5)])
        self.assertEqual((s.engaged_min, s.waiting_min), (25, 15))

    def test_stacked_jobs_count_once(self):
        (s,) = trips.sessionize([trip(0, 30, 5), trip(10, 10, 5), trip(40, 10, 5)])
        self.assertEqual((s.engaged_min, s.waiting_min), (40, 10))


class Load(unittest.TestCase):
    def write(self, text):
        f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False)
        f.write(text)
        f.close()
        return f.name

    def test_money_formats_and_sorting(self):
        path = self.write("Start,End,Pay,Tips\n2026-09-07T10:00,2026-09-07T10:20,\"$1,012.50\",$2\n"
                          "2026-09-07T09:00,2026-09-07T09:10,4,\n")
        ts = trips.load(path)
        self.assertEqual([t.pay for t in ts], [4.0, 1012.5])
        self.assertEqual(ts[1].tips, 2.0)

    def test_errors_name_the_line(self):
        path = self.write("start,end,pay\n2026-09-07T10:00,2026-09-07T09:00,4\n")
        with self.assertRaisesRegex(trips.TripError, "line 2"):
            trips.load(path)

    def test_missing_column(self):
        with self.assertRaisesRegex(trips.TripError, "pay"):
            trips.load(self.write("start,end\n"))


class Analysis(unittest.TestCase):
    def test_hourly_counts_waiting_and_costs(self):
        # 2 trips, 30 paid min + 30 waiting = 1 hour; $40 gross - 10 mi * $1 = $30/h
        ts = [trip(0, 15, 18, miles=5, tips=2), trip(45, 15, 20, miles=5)]
        a = analysis.audit(ts, trips.sessionize(ts), analysis.Settings(min_wage=31, cost_per_mile=1))
        self.assertAlmostEqual(a.total.net_hourly, 30)
        self.assertAlmostEqual(a.total.waiting_share, 0.5)
        self.assertEqual(len(a.weeks_below), 1)

    def test_take_rate_uses_only_trips_with_fare(self):
        ts = [trip(0, 10, 6, fare=10), trip(20, 10, 99)]
        a = analysis.audit(ts, trips.sessionize(ts))
        self.assertAlmostEqual(a.total.take_rate, 0.4)

    def test_fit_recovers_exact_rule(self):
        ts = [trip(i * 60, 5 + i % 4 * 7, 0, miles=1 + i % 5) for i in range(20)]
        ts = [Trip(t.start, t.end, 2 + 0.9 * t.miles + 0.2 * t.minutes, miles=t.miles) for t in ts]
        m = analysis.fit_pay(ts)
        self.assertAlmostEqual(m.base, 2, places=6)
        self.assertAlmostEqual(m.per_mile, 0.9, places=6)
        self.assertAlmostEqual(m.per_min, 0.2, places=6)
        self.assertAlmostEqual(m.r2, 1, places=6)

    def test_degenerate_fit_returns_none(self):
        self.assertIsNone(analysis.fit_pay([trip(i * 60, 10, 5, miles=2) for i in range(10)]))

    def test_sample_shows_the_planted_pay_cut(self):
        ts = [trips.parse_row({k: str(v) for k, v in r.items()}) for r in sample.generate()]
        ts.sort(key=lambda t: t.start)
        a = analysis.audit(ts, trips.sessionize(ts))
        self.assertLess(a.monthly_change, -0.03)
        self.assertTrue(any("same work fell" in f for f in a.findings))


class Outputs(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.csv = self.dir / "trips.csv"
        sample.write(self.csv, weeks=6, seed=1)

    def run_cli(self, *argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = cli.main([str(a) for a in argv])
        return code, buf.getvalue()

    def test_analyze_writes_reports(self):
        html, js = self.dir / "r.html", self.dir / "s.json"
        code, out = self.run_cli("analyze", self.csv, "--html", html, "--json", js)
        self.assertEqual(code, 0)
        self.assertIn("TAKEHOME", out)
        self.assertIn("<svg", html.read_text())
        data = json.loads(js.read_text())
        self.assertEqual(len(data["weeks"]), 6)
        self.assertNotIn("start", js.read_text())  # no raw timestamps leave the device

    def test_pool_combines_workers(self):
        paths = []
        for seed in (1, 2, 3):
            sample.write(self.csv, weeks=6, seed=seed)
            paths.append(self.dir / f"{seed}.json")
            self.run_cli("analyze", self.csv, "--json", paths[-1])
        code, out = self.run_cli("pool", *paths, "--json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["workers"], 3)
        self.assertIn("3 workers", pool.pool_text(pool.pool(pool.load_summaries(paths))))

    def test_bad_input_exits_2(self):
        bad = self.dir / "bad.csv"
        bad.write_text("start,end\n")
        with redirect_stderr(io.StringIO()) as err:
            self.assertEqual(cli.main(["analyze", str(bad)]), 2)
        self.assertIn("missing column", err.getvalue())


if __name__ == "__main__":
    unittest.main()
