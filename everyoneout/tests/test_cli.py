import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from everyoneout.__main__ import main
from everyoneout.town import InputError, clock, load_town, minutes_until, parse_clock

MILLBROOK = Path(__file__).parents[1] / "examples" / "millbrook"
FILES = {
    "homes.csv": "name,lat,lon,seats,wheelchairs\nA,45.00,7.00,1,0\nB,45.01,7.00,2,0\n",
    "vehicles.csv": "name,lat,lon,seats,wheelchairs,ready\nCar,45.00,7.01,4,0,\n",
    "shelters.csv": "name,lat,lon,room,step_free\nHall,45.02,7.00,10,yes\n",
}


class CliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for name, text in FILES.items():
            self.write(name, text)

    def write(self, name, text):
        (self.folder / name).write_text(text, encoding="utf-8")

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_everyone_out(self):
        code, out, _ = self.run_cli(self.folder, "--now", "14:00", "--deadline", "15:00")
        self.assertEqual(code, 0)
        self.assertIn("All 3 people out", out)
        self.assertNotIn("NO RIDE", out)

    def test_example_names_who_is_left_and_the_fix(self):
        code, out, _ = self.run_cli(MILLBROOK, "--now", "14:00", "--deadline", "16:00")
        self.assertEqual(code, 1)
        for words in ("31 of 36", "Ravi Menon", "3 of 7 wheelchair users", "1 more wheelchair van"):
            self.assertIn(words, out)

    def test_html_escapes_names(self):
        self.write("homes.csv", FILES["homes.csv"].replace("A,", "<script>x</script>,"))
        page = self.folder / "plan.html"
        self.run_cli(self.folder, "--now", "14:00", "--deadline", "15:00", "--html", page)
        text = page.read_text(encoding="utf-8")
        self.assertNotIn("<script", text)
        self.assertIn("&lt;script&gt;", text)

    def test_driver_sheet_does_not_name_other_passengers(self):
        self.write("vehicles.csv", FILES["vehicles.csv"].replace("4,0", "1,0") + "Bus,45.0,7.02,2,0,\n")
        page = self.folder / "plan.html"
        self.run_cli(self.folder, "--now", "14:00", "--deadline", "15:00", "--html", page)
        sheets = page.read_text(encoding="utf-8").split('class="sheet"')[1:]
        self.assertEqual(len(sheets), 2)
        for sheet, own, other in ((sheets[0], "1. A", "2. B"), (sheets[1], "2. B", "1. A")):
            self.assertIn(own, sheet)
            self.assertNotIn(other, sheet)

    def test_input_errors_say_where(self):
        cases = {
            "homes.csv line 2: seats 'x'": ("homes.csv", "1,0\nB", "x,0\nB"),
            "used twice": ("homes.csv", "B,", "A,"),
            "nobody to collect": ("homes.csv", "1,0\nB", "0,0\nB"),
            "missing column room": ("shelters.csv", "room", "beds"),
            "must be yes or no": ("shelters.csv", "10,yes", "10,maybe"),
            "lat nan is out of range": ("homes.csv", "45.01", "nan"),
        }
        for words, (file, old, new) in cases.items():
            with self.subTest(words):
                self.write(file, FILES[file].replace(old, new))
                code, _, err = self.run_cli(self.folder, "--now", "14:00", "--deadline", "15:00")
                self.write(file, FILES[file])
                self.assertEqual(code, 2)
                self.assertIn(words, err)

    def test_known_travel_times(self):
        self.write("travel.csv", "from,to,minutes\nA,B,7\nB,Hall,closed\nHall,B,3\n")
        travel = load_town(self.folder, 0, 60).travel
        a, b, hall = 0, 1, 3
        self.assertEqual((travel[a][b], travel[b][a]), (7, 7))
        self.assertEqual((travel[b][hall], travel[hall][b]), (float("inf"), 3))
        self.write("travel.csv", "from,to,minutes\nA,Nowhere,7\n")
        with self.assertRaisesRegex(InputError, "Nowhere"):
            load_town(self.folder, 0, 60)

    def test_estimated_travel_time(self):
        # 0.01 degrees of latitude is 1.112 km. At 25 km/h with a 1.4 detour: 3.74 minutes.
        self.assertAlmostEqual(load_town(self.folder, 0, 60).travel[0][1], 3.74, places=2)

    def test_clock_times_cross_midnight(self):
        self.assertEqual(clock(parse_clock("23:50"), 20), "00:10")
        self.assertEqual(minutes_until(parse_clock("23:50"), parse_clock("00:10")), 20)
        self.assertEqual(minutes_until(parse_clock("14:00"), parse_clock("13:30")), 0)
        self.assertEqual(load_town(self.folder, 23 * 60, 60).deadline, 120)


if __name__ == "__main__":
    unittest.main()
