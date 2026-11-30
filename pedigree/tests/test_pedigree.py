import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from pedigree import Policy, audit, load, resolve, summarize
from pedigree.cli import main
from pedigree.manifest import Record

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples" / "manifest.csv"
OPTOUT = ROOT / "examples" / "optout.txt"


def verdict(policy=Policy(), **fields):
    return audit([Record(row=1, **fields)], policy)[0]


class Licenses(unittest.TestCase):
    def test_creative_commons_any_spelling(self):
        for raw, lid in [("CC BY-NC-SA 4.0", "CC-BY-NC-SA-4.0"),
                         ("cc-by 2.0", "CC-BY-2.0"),
                         ("Creative Commons Attribution-NonCommercial 3.0", "CC-BY-NC-3.0"),
                         ("CC BY-ND", "CC-BY-ND-4.0")]:
            self.assertEqual(resolve(raw)[0].id, lid, raw)

    def test_aliases_and_spdx(self):
        self.assertEqual(resolve("CC0")[0].id, "CC0-1.0")
        self.assertEqual(resolve("apache 2.0")[0].id, "Apache-2.0")
        self.assertEqual(resolve("bsd-3-clause")[0].id, "BSD-3-Clause")
        self.assertEqual(resolve("Public Domain")[0].id, "PDM")

    def test_unrecognized_is_flagged(self):
        lic, ok = resolve("custom EULA")
        self.assertEqual((lic.id, ok), ("UNKNOWN", False))
        self.assertEqual(resolve("")[1], True)  # blank is a known state: no license


class Rules(unittest.TestCase):
    def test_noncommercial_depends_on_use(self):
        rec = dict(id="x", source="https://a.org/1", license="CC BY-NC 4.0", author="A")
        self.assertEqual(verdict(**rec).verdict, "block")
        self.assertEqual(verdict(Policy(use="research"), **rec).verdict, "pass")

    def test_share_alike_only_matters_when_shipping_data(self):
        rec = dict(id="x", source="https://a.org/1", license="CC BY-SA 4.0", author="A")
        self.assertEqual(verdict(**rec).verdict, "pass")
        self.assertEqual(verdict(Policy(ship="dataset"), **rec).verdict, "warn")

    def test_missing_license_and_arr_block(self):
        self.assertEqual(verdict(id="x", source="s").findings[0].code, "no-license")
        self.assertEqual(verdict(id="x", source="s", license="All rights reserved").verdict, "block")

    def test_consent_withdrawn_blocks_even_cc0(self):
        r = verdict(id="x", source="https://a.org", license="CC0", consent="withdrawn")
        self.assertEqual(r.verdict, "block")

    def test_optout_matches_subdomains(self):
        p = Policy(optout=frozenset({"example.com"}))
        r = verdict(p, id="x", source="https://www.blog.example.com/p", license="MIT", author="A")
        self.assertIn("opted-out", [f.code for f in r.findings])

    def test_duplicates_ignore_trailing_slash(self):
        recs = [Record(row=i, id=str(i), source="https://a.org/x" + "/" * i, license="MIT", author="A")
                for i in (1, 2)]
        self.assertEqual([r.verdict for r in audit(recs, Policy())], ["pass", "warn"])


class EndToEnd(unittest.TestCase):
    def test_example_manifest_summary(self):
        results = audit(load(EXAMPLE), Policy(optout=frozenset({"artstation.example"})))
        s = summarize(results)
        self.assertEqual((s["total"], s["pass"], s["warn"], s["block"]), (14, 5, 3, 6))

    def test_jsonl_loads_with_alias_columns(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "m.jsonl"
            p.write_text('{"title": "a", "url": "https://x.org", "licence": "MIT", "creator": "Z"}\n')
            rec = load(p)[0]
            self.assertEqual((rec.id, rec.source, rec.license, rec.author), ("a", "https://x.org", "MIT", "Z"))

    def test_cli_outputs_and_exit_codes(self):
        with tempfile.TemporaryDirectory() as d:
            out = io.StringIO()
            with redirect_stdout(out):
                code = main([str(EXAMPLE), "--json", "--optout", str(OPTOUT),
                             "--clean", f"{d}/c.csv", "--attribution", f"{d}/A.md", "--svg", f"{d}/c.svg"])
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(out.getvalue())["summary"]["block"], 6)
            self.assertEqual(len(Path(f"{d}/c.csv").read_text().splitlines()), 1 + 8)
            self.assertIn("<svg", Path(f"{d}/c.svg").read_text())
            self.assertIn("Lee Chen", Path(f"{d}/A.md").read_text())
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([str(EXAMPLE), "--fail-on", "never"]), 0)
                self.assertEqual(main(["missing.csv"]), 2)


if __name__ == "__main__":
    unittest.main()
