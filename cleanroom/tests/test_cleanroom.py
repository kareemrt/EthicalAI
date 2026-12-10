"""Run with:  python -m unittest discover tests"""

import gzip
import json
import tempfile
import unittest
from pathlib import Path

from cleanroom import benchmark, cli, corpus, inflation
from cleanroom.scan import scan, verdict
from cleanroom.text import tokens

ROOT = Path(__file__).resolve().parent.parent
EX = ROOT / "examples"

Q = "Why does a single large wildfire season noticeably worsen air quality in distant cities?"


def run(bench_lines, corpus_files, **kw):
    """Write a tiny benchmark + corpus to a temp dir and scan it."""
    d = Path(tempfile.mkdtemp())
    (d / "b.jsonl").write_text("\n".join(json.dumps(x) for x in bench_lines))
    for name, body in corpus_files.items():
        p = d / "c" / name
        p.parent.mkdir(exist_ok=True)
        if name.endswith(".gz"):
            with gzip.open(p, "wt") as f:
                f.write(body)
        else:
            p.write_text(body)
    items = benchmark.load(d / "b.jsonl")
    return scan(benchmark.Index(items, kw.get("n", 13)), [str(d / "c")])


class TextTests(unittest.TestCase):
    def test_normalisation_ignores_case_punctuation_and_width(self):
        self.assertEqual(tokens("The Cat—sat!  ON\tthe ＭＡＴ."), ["the", "cat", "sat", "on", "the", "mat"])

    def test_verdict_thresholds(self):
        self.assertEqual(verdict(0.0), "clean")
        self.assertEqual(verdict(0.5), "partial")
        self.assertEqual(verdict(0.8), "contaminated")


class ScanTests(unittest.TestCase):
    def test_verbatim_leak_is_contaminated(self):
        rep = run([{"id": "a", "question": Q}], {"x.txt": f"intro text. {Q} outro."})
        self.assertEqual(rep.findings[0].verdict, "contaminated")
        self.assertEqual(rep.findings[0].overlap, 1.0)

    def test_reformatted_and_line_wrapped_leak_is_caught(self):
        wrapped = Q.upper().replace(" ", "\n", 3).replace("?", "??")
        rep = run([{"id": "a", "question": Q}], {"x.txt": wrapped})
        self.assertEqual(rep.findings[0].verdict, "contaminated")

    def test_unrelated_text_is_clean(self):
        rep = run([{"id": "a", "question": Q}], {"x.txt": "Wildfires are bad for air quality. " * 20})
        self.assertEqual(rep.findings[0].verdict, "clean")

    def test_partial_leak(self):
        half = " ".join(Q.split()[:9])
        rep = run([{"id": "a", "question": Q}], {"x.txt": half}, n=5)
        self.assertEqual(rep.findings[0].verdict, "partial")

    def test_jsonl_and_gzip_corpora(self):
        rep = run([{"id": "a", "question": Q}, {"id": "b", "question": Q.replace("wildfire", "volcanic")}],
                  {"r.jsonl": json.dumps({"text": Q}) + "\n", "z.txt.gz": Q.replace("wildfire", "volcanic")})
        self.assertEqual([f.verdict for f in rep.findings], ["contaminated", "contaminated"])
        self.assertTrue(rep.findings[0].where.endswith("r.jsonl:1"))

    def test_short_items_use_whole_item_gram_or_are_skipped(self):
        short = "Which gas from thawing permafrost is most potent?"   # 8 tokens
        rep = run([{"id": "s", "question": short}, {"id": "t", "question": "Too short."}],
                  {"x.txt": f"Quiz: {short}"})
        self.assertEqual([f.verdict for f in rep.findings], ["contaminated", "skipped"])

    def test_leak_split_across_block_boundary(self):
        old = corpus.BLOCK_LINES
        corpus.BLOCK_LINES = 2
        try:
            words = Q.split()
            body = "filler\n" + " ".join(words[:6]) + "\n" + " ".join(words[6:]) + "\nmore\n"
            rep = run([{"id": "a", "question": Q}], {"x.txt": body})
        finally:
            corpus.BLOCK_LINES = old
        self.assertEqual(rep.findings[0].verdict, "contaminated")
        self.assertTrue(rep.findings[0].where.endswith("x.txt:2"))


class ExampleTests(unittest.TestCase):
    def test_bundled_example_end_to_end(self):
        items = benchmark.load(EX / "benchmark.jsonl")
        rep = scan(benchmark.Index(items), [str(EX / "corpus")])
        self.assertEqual(rep.counts, {"clean": 14, "partial": 1, "contaminated": 5, "skipped": 0})
        infl = inflation.compare(rep, inflation.load_scores(str(EX / "scores.jsonl")))
        self.assertAlmostEqual(infl.gap, 42.857, places=2)

    def test_cli_write_clean_and_fail_over(self):
        out = Path(tempfile.mkdtemp()) / "clean.jsonl"
        args = [str(EX / "benchmark.jsonl"), str(EX / "corpus"), "--format", "json"]
        self.assertEqual(cli.main(args + ["--write-clean", str(out)]), 0)
        self.assertEqual(len(out.read_text().splitlines()), 14)
        self.assertEqual(cli.main(args + ["--fail-over", "0.1"]), 1)


if __name__ == "__main__":
    unittest.main()
