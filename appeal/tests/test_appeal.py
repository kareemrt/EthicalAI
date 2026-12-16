"""Run with: python -m unittest discover -s tests"""
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path

from appeal import ledger, page
from appeal.cli import main
from appeal.letter import Case, render
from appeal.rights import add_period, all_rights, catalogue, due_date, get, match

REQUIRED = {"id", "title", "region", "domains", "when", "law", "subject", "basis",
            "asks", "clock", "escalate", "escalate_link", "sources"}


class Catalogue(unittest.TestCase):
    """The legal content is data, so guard its shape as strictly as code."""

    def test_every_right_is_complete_and_consistent(self):
        cat = catalogue()
        ids = [r["id"] for r in all_rights()]
        self.assertEqual(len(ids), len(set(ids)), "duplicate ids")
        for r in all_rights():
            with self.subTest(r["id"]):
                self.assertFalse(REQUIRED - r.keys(), f"missing {REQUIRED - r.keys()}")
                self.assertIn(r["region"], cat["regions"])
                self.assertTrue(set(r["domains"]) <= set(cat["domains"]) | {"*"})
                self.assertIn(r["clock"]["unit"], ("day", "month"))
                self.assertTrue(r["asks"])
                for url in r["sources"] + [r["escalate_link"]]:
                    self.assertTrue(url.startswith("https://"), url)

    def test_template_only_uses_known_fields(self):
        fields = set(re.findall(r"\{(\w+)\}", catalogue()["template"]))
        self.assertEqual(fields, {"name", "contact", "today", "org", "subject", "ref_line",
                                  "decision_date", "decision", "law", "basis", "statement",
                                  "asks", "clock_sentence", "due", "escalate"})


class Matching(unittest.TestCase):
    def test_state_inherits_federal_rights_but_not_other_states(self):
        ids = {r["id"] for r in match("us-ca", "credit")}
        self.assertIn("us-ecoa-reasons", ids)
        self.assertIn("us-ca-ccpa", ids)
        self.assertNotIn("us-co-ai-act", ids)
        self.assertNotIn("eu-gdpr-adm", ids)

    def test_domain_filter_and_wildcard(self):
        ids = {r["id"] for r in match("eu", "platform")}
        self.assertEqual(ids, {"eu-gdpr-adm", "eu-dsa-appeal"})

    def test_unknown_right(self):
        with self.assertRaises(KeyError):
            get("nope")


class Clock(unittest.TestCase):
    def test_days(self):
        self.assertEqual(add_period(date(2026, 12, 16), 30, "day"), date(2027, 1, 15))

    def test_months_roll_year_and_clamp_month_end(self):
        self.assertEqual(add_period(date(2026, 12, 16), 1, "month"), date(2027, 1, 16))
        self.assertEqual(add_period(date(2027, 1, 31), 1, "month"), date(2027, 2, 28))
        self.assertEqual(add_period(date(2028, 1, 31), 1, "month"), date(2028, 2, 29))

    def test_due_date_uses_the_rights_clock(self):
        self.assertEqual(due_date(get("us-ca-ccpa"), date(2026, 1, 1)), date(2026, 2, 15))


class Letter(unittest.TestCase):
    def test_every_right_renders_without_leftover_placeholders(self):
        case = Case(org="Acme", decision="rejected me.", ref="X1", statement="It was wrong.",
                    sent=date(2026, 12, 16))
        for r in all_rights():
            with self.subTest(r["id"]):
                text = render(r, case)
                self.assertNotRegex(text, r"\{\w+\}")
                self.assertIn("Acme rejected me. I am writing", text)
                self.assertIn(r["law"], text)
                self.assertIn("My point of view: It was wrong.", text)
                self.assertIn(f"{len(r['asks'])}. ", text)

    def test_statutory_vs_suggested_wording(self):
        case = Case(org="A", decision="b", sent=date(2026, 12, 16))
        self.assertIn("You are required to respond", render(get("us-ecoa-reasons"), case))
        self.assertIn("Please respond within 30 days", render(get("us-co-ai-act"), case))
        self.assertIn("by 16 January 2027", render(get("eu-gdpr-adm"), case))

    def test_user_text_with_braces_is_not_interpreted(self):
        text = render(get("eu-gdpr-adm"), Case(org="{org}", decision="{basis}"))
        self.assertIn("{org} {basis}", text)


class Ledger(unittest.TestCase):
    def test_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "l.json"
            e = ledger.add("us-ecoa-reasons", "Acme", date(2026, 1, 1), path)
            self.assertEqual((e["n"], e["due"]), (1, "2026-01-31"))
            self.assertEqual(ledger.status(e, date(2026, 1, 21)), ("waiting", 10))
            self.assertEqual(ledger.status(e, date(2026, 2, 3)), ("overdue", -3))
            ledger.add("eu-gdpr-adm", "Beta", date(2026, 1, 1), path)
            ledger.close(1, date(2026, 2, 3), path)
            first, second = ledger.load(path)
            self.assertEqual(ledger.status(first, date(2026, 3, 1))[0], "closed")
            self.assertEqual(second["n"], 2)


class Page(unittest.TestCase):
    def test_page_embeds_catalogue_and_is_offline(self):
        html = page.build()
        self.assertNotIn("/*RIGHTS*/null", html)
        blob = html.split("const DATA = ", 1)[1].split(";\nconst $", 1)[0]
        self.assertEqual(json.loads(blob.replace("<\\/", "</")), catalogue())
        self.assertNotRegex(html, r"<(script|link)[^>]+(src|href)=")

    def test_shipped_example_page_is_up_to_date(self):
        shipped = Path(__file__).parent.parent / "examples" / "appeal.html"
        self.assertEqual(shipped.read_text(encoding="utf-8"), page.build(),
                         "run: python -m appeal page -o examples/appeal.html")


class CLI(unittest.TestCase):
    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main(list(argv))
        return code, out.getvalue()

    def test_rights_show_letter(self):
        code, out = self.run_cli("rights", "--where", "us-nyc", "--about", "employment")
        self.assertEqual(code, 0)
        self.assertIn("us-nyc-aedt", out)
        self.assertIn("Local Law 144", self.run_cli("show", "us-nyc-aedt")[1])
        code, out = self.run_cli("letter", "eu-dsa-appeal", "--org", "Flick", "--decision",
                                 "suspended my account", "--sent", "2026-12-16")
        self.assertIn("by 30 December 2026", out)

    def test_track_strict_exit_code_for_cron(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp) / "l.json")
            self.run_cli("track", "add", "us-ecoa-reasons", "--org", "Acme",
                         "--sent", "2026-01-01", "--ledger", path)
            code, out = self.run_cli("track", "--strict", "--today", "2026-03-01", "--ledger", path)
            self.assertEqual(code, 2)
            self.assertIn("overdue", out)


if __name__ == "__main__":
    unittest.main()
