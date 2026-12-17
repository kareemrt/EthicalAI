import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from invite import analyze, fix
from invite.checks import reading_ease, strip_markup
from invite.cli import main

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
CLEAN_FOOTER = ("Pay: $80,000-$95,000 per year. We are an equal opportunity employer. "
                "Ask us for any accommodation you need.")


def rules(text):
    return [f.rule for f in analyze(text).issues]


class PhraseRules(unittest.TestCase):
    def test_age_coded_language(self):
        found = rules("We want a young digital native, ideally a recent graduate.")
        self.assertIn("age.young", found)
        self.assertIn("age.digital-native", found)
        self.assertIn("age.recent-grad", found)

    def test_specific_rule_beats_generic_overlap(self):
        found = rules("He or she will report to the CTO.")
        self.assertIn("gender.they", found)
        self.assertNotIn("gender.pronoun", found)

    def test_word_boundaries(self):
        found = rules("The theme of the team is shared ownership.")
        self.assertNotIn("gender.pronoun", found)

    def test_native_speaker_and_hero_jargon(self):
        found = rules("Native English speaker. Rockstar ninjas only.")
        self.assertIn("origin.native-speaker", found)
        self.assertEqual(found.count("culture.hero"), 2)


class StructureRules(unittest.TestCase):
    def test_missing_pay_flags_vague_line(self):
        r = analyze("Great role.\nCompetitive salary, DOE.")
        pay = [f for f in r.issues if f.rule == "pay.missing"]
        self.assertEqual(pay[0].line, 2)

    def test_pay_range_satisfies(self):
        self.assertNotIn("pay.missing", rules("Pay: $80,000–$95,000 per year."))
        self.assertNotIn("pay.missing", rules("€60k to €70k"))
        self.assertIn("pay.missing", rules("We offer a 401k match."))

    def test_degree_needs_equivalent_clause(self):
        self.assertIn("requirements.degree", rules("- Bachelor's degree required"))
        self.assertNotIn("requirements.degree", rules("- Bachelor's degree or equivalent experience required"))

    def test_requirement_overload(self):
        ad = "Requirements\n" + "\n".join(f"- skill {i}" for i in range(10))
        self.assertIn("requirements.overload", rules(ad))
        self.assertNotIn("requirements.overload", rules("Requirements\n- a\n- b\n"))


class GenderCoding(unittest.TestCase):
    def test_masculine_balance(self):
        r = analyze("Competitive, decisive, ambitious leader.")
        self.assertEqual(r.coding, "masculine-coded")
        self.assertIn("coded.balance", [f.rule for f in r.issues])

    def test_balanced_ad_not_flagged(self):
        r = analyze("A decisive, supportive, collaborative leader who is kind.")
        self.assertNotIn("coded.balance", [f.rule for f in r.issues])


class Scoring(unittest.TestCase):
    def test_clean_ad_scores_100(self):
        self.assertEqual(analyze(CLEAN_FOOTER).score, 100)

    def test_examples_rank_correctly(self):
        before = analyze((EXAMPLES / "before.md").read_text())
        after = analyze((EXAMPLES / "after.md").read_text())
        self.assertLess(before.score, 40)
        self.assertGreaterEqual(after.score, 85)

    def test_repeats_are_discounted(self):
        one = analyze(CLEAN_FOOTER + "\nhe").score
        many = analyze(CLEAN_FOOTER + "\nhe he he he he he").score
        self.assertEqual(100 - many, 2 * (100 - one))


class Fixing(unittest.TestCase):
    def test_safe_replacements_keep_case(self):
        out = fix(analyze("Salesman wanted. He or she will be a rockstar.\n"))
        self.assertEqual(out, "Salesperson wanted. They will be an expert.\n")

    def test_fix_leaves_judgment_calls_alone(self):
        self.assertEqual(fix(analyze("Young team.")), "Young team.")


class Helpers(unittest.TestCase):
    def test_reading_ease_range(self):
        words, ease = reading_ease("The cat sat on the mat. It was warm.")
        self.assertEqual(words, 9)
        self.assertGreater(ease, 90)

    def test_strip_markup(self):
        self.assertEqual(strip_markup("<ul><li>Go</li><li>Rust</li></ul>").split(), ["-", "Go", "-", "Rust"])


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(list(args))
        return code, buf.getvalue()

    def test_json_and_gate(self):
        code, out = self.run_cli(str(EXAMPLES / "before.md"), "-f", "json", "--min-score", "70")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)[0]["grade"], "Needs work")
        code, _ = self.run_cli(str(EXAMPLES / "after.md"), "--min-score", "70")
        self.assertEqual(code, 0)

    def test_html_is_self_contained(self):
        _, out = self.run_cli(str(EXAMPLES / "before.md"), "-f", "html")
        self.assertIn("<mark class=\"high\"", out)
        self.assertNotIn("<script src", out)


if __name__ == "__main__":
    unittest.main()
