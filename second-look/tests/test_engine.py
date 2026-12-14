"""Run with:  python -m unittest discover tests"""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from secondlook import analyze, load_rules  # noqa: E402
from secondlook.links import check_link, parse_host  # noqa: E402
import sync_rules  # noqa: E402

CASES = json.loads((ROOT / "tests" / "cases.json").read_text(encoding="utf-8"))
LINKS = load_rules()["links"]


class TestCases(unittest.TestCase):
    def test_shared_cases(self):
        for case in CASES:
            with self.subTest(case["name"]):
                report = analyze(case["text"])
                self.assertEqual(sorted(f["id"] for f in report["findings"]), sorted(case["ids"]))
                self.assertEqual(report["level"], case["level"])

    def test_evidence_points_into_text(self):
        for case in CASES:
            for f in analyze(case["text"])["findings"]:
                for e in f["evidence"]:
                    self.assertEqual(len(e["text"]), e["end"] - e["start"])

    def test_empty_message_is_low(self):
        self.assertEqual(analyze("")["level"], "low")


class TestLinks(unittest.TestCase):
    def test_parse_host(self):
        self.assertEqual(parse_host("https://user@Evil.com:8080/x"), ("evil.com", True))
        self.assertEqual(parse_host("www.example.org/path"), ("www.example.org", False))

    def test_official_domains_pass(self):
        for url in ["https://www.paypal.com/signin", "https://smile.amazon.co.uk", "https://www.irs.gov"]:
            self.assertEqual(check_link(url, LINKS), [], url)

    def test_lookalikes_flagged(self):
        for url in ["paypa1.com/login", "https://secure-amaz0n.co/verify", "http://chasebank-alerts.net"]:
            self.assertIn("link_lookalike", check_link(url, LINKS), url)

    def test_brand_substrings_not_flagged(self):
        for url in ["https://purchase.example.com", "https://startups.io", "https://firstbank.com"]:
            self.assertNotIn("link_lookalike", check_link(url, LINKS), url)


class TestWebBundle(unittest.TestCase):
    def test_rules_js_in_sync(self):
        self.assertEqual(sync_rules.DST.read_text(encoding="utf-8"), sync_rules.render(),
                         "web/rules.js is stale: run python scripts/sync_rules.py")


if __name__ == "__main__":
    unittest.main()
