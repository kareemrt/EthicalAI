import contextlib
import csv
import io
import tempfile
import unittest
from pathlib import Path

from lastbus.__main__ import main

DEMO = Path(__file__).parent.parent / "examples"


def run(*extra, before="before.zip", after="after.zip", places=DEMO / "places.csv"):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main([str(DEMO / before), str(DEMO / after), "--places", str(places),
              "--homes", str(DEMO / "homes.csv"), "--date", "2026-03-04", *extra])
    return out.getvalue()


class Demo(unittest.TestCase):
    def test_finds_the_cut_and_the_fix(self):
        out = run()
        self.assertIn("no way home", out)
        self.assertIn("no way there in time", out)
        self.assertIn("worth restoring first", out)

    def test_same_timetable_means_no_change(self):
        out = run(after="before.zip")
        self.assertEqual(out.count("; 0 no longer can"), 5)
        self.assertNotIn("restoring", out)

    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            run("--csv", f"{d}/r.csv", "--html", f"{d}/r.html", "--restore", "0")
            with open(f"{d}/r.csv", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 36 * 5)
            for r in rows:
                self.assertEqual(bool(r["reason"]), r["status"] == "lost")
            page = Path(d, "r.html").read_text(encoding="utf-8")
            self.assertEqual(page.count("<svg viewBox=\"0 0"), 5)
            self.assertNotIn("http", page)  # the report loads nothing from the network

    def test_names_are_escaped_and_bad_rows_located(self):
        with tempfile.TemporaryDirectory() as d:
            places = Path(d, "p.csv")
            head = "name,lat,lon,arrive_by,leave_after\n"
            places.write_text(head + "<script>x</script>,44,-90,09:00,17:00\n")
            run("--html", f"{d}/r.html", places=places)
            self.assertNotIn("<script>", Path(d, "r.html").read_text(encoding="utf-8"))
            places.write_text(head + "Clinic,44,-90,nine,17:00\n")
            with self.assertRaisesRegex(SystemExit, "row 1"):
                run(places=places)


if __name__ == "__main__":
    unittest.main()
