import io
import json
import unittest
import xml.etree.ElementTree as ET
from contextlib import redirect_stdout
from pathlib import Path

from cardlint import lint, parse, render
from cardlint.cli import main

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def status(card_text, check_id):
    return next(r for r in lint(parse(card_text)).results if r.check.id == check_id)


class ParseTests(unittest.TestCase):
    def test_front_matter_scalars_and_lists(self):
        card = parse("---\nlicense: mit\ndatasets:\n  - a/b\n  - c/d\n---\n# T\n")
        self.assertEqual(card.meta["license"], "mit")
        self.assertEqual(card.meta["datasets"], ["a/b", "c/d"])

    def test_parent_section_includes_children(self):
        card = parse("## Uses\n### Direct Use\nsorting mail\n## Other\nx")
        uses = next(s for s in card.sections if s.title == "Uses")
        self.assertIn("sorting mail", uses.content)
        self.assertNotIn("x", uses.content.split())

    def test_headings_inside_code_blocks_are_ignored(self):
        card = parse("## Real\n```\n# not a heading\n```\n")
        self.assertEqual([s.title for s in card.sections], ["Real"])

    def test_line_numbers_account_for_front_matter(self):
        card = parse("---\nlicense: mit\n---\n\n## Intended Use\n")
        self.assertEqual(card.sections[0].line, 5)


class CheckTests(unittest.TestCase):
    def test_template_placeholder_is_empty_not_pass(self):
        r = status("## Bias, Risks, and Limitations\n<!-- explain -->\n[More Information Needed]\n", "limitations")
        self.assertEqual(r.status, "empty")
        self.assertIn("More Information Needed", r.detail)

    def test_labels_with_placeholder_values_are_empty(self):
        r = status("## Environmental Impact\n- **Hours used:** [More Information Needed]\n", "environment")
        self.assertEqual(r.status, "empty")

    def test_evaluation_without_numbers_is_weak(self):
        r = status("## Evaluation\n" + "It works really well on many tasks. " * 5, "evaluation")
        self.assertEqual(r.status, "weak")

    def test_evaluation_with_numbers_passes(self):
        r = status("## Evaluation\n" + "Accuracy on the held-out set is 91.2% overall. " * 3, "evaluation")
        self.assertEqual(r.status, "pass")

    def test_passing_mention_earns_partial_credit(self):
        r = status("# Card\nThis model should not be used for medical advice.\n", "out_of_scope")
        self.assertEqual((r.status, r.line), ("weak", 2))

    def test_license_from_front_matter(self):
        self.assertEqual(status("---\nlicense: apache-2.0\n---\n", "license").status, "pass")

    def test_overclaim_is_flagged_with_line(self):
        r = status("# Card\n\nOur model is bias-free.\n", "overclaims")
        self.assertEqual((r.status, r.line), ("fail", 3))

    def test_claims_inside_comments_are_ignored(self):
        self.assertEqual(status("<!-- never say it is bias-free -->\n", "overclaims").status, "pass")


class ExampleTests(unittest.TestCase):
    def test_good_example_scores_high(self):
        report = lint(parse((EXAMPLES / "good_card.md").read_text()))
        self.assertGreaterEqual(report.score, 90)
        self.assertEqual(report.grade, "A")

    def test_sparse_example_scores_low_with_fixes(self):
        report = lint(parse((EXAMPLES / "sparse_card.md").read_text()))
        self.assertLess(report.score, 40)
        self.assertEqual(len(report.fixes()), 5)


class OutputTests(unittest.TestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main([str(a) for a in args])
        return code, buf.getvalue()

    def test_json_output(self):
        code, out = self.run_cli(EXAMPLES / "sparse_card.md", "-f", "json")
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual(len(data[0]["results"]), 13)

    def test_fail_under_sets_exit_code(self):
        self.assertEqual(self.run_cli(EXAMPLES / "sparse_card.md", "--fail-under", "60")[0], 1)
        self.assertEqual(self.run_cli(EXAMPLES / "good_card.md", "--fail-under", "60")[0], 0)

    def test_directory_summary(self):
        code, out = self.run_cli(EXAMPLES, "--summary")
        self.assertIn("2 card(s)", out)

    def test_missing_file_is_usage_error(self):
        self.assertEqual(main(["does-not-exist.md"]), 2)

    def test_svg_is_well_formed(self):
        report = lint(parse((EXAMPLES / "sparse_card.md").read_text(), "sparse_card.md"))
        root = ET.fromstring(render.svg(report))
        self.assertTrue(root.tag.endswith("svg"))

    def test_markdown_has_table(self):
        report = lint(parse((EXAMPLES / "good_card.md").read_text(), "good_card.md"))
        self.assertIn("| ✅ | Intended use |", render.markdown(report))


if __name__ == "__main__":
    unittest.main()
