import unittest

from witness import analyze


def entry(**data):
    return {"data": data}


class OversightTest(unittest.TestCase):
    def test_rubber_stamp_flagged(self):
        log = [entry(model="m", decision="approve", reviewer=f"r{i % 3}",
                     review_seconds=3, overridden=False) for i in range(30)]
        [s] = analyze(log)
        self.assertEqual(s.coverage, 1.0)
        self.assertTrue(any("rubber-stamp" in f for f in s.flags))

    def test_genuine_review_not_flagged(self):
        log = [entry(model="m", decision="deny", reviewer=f"r{i % 3}",
                     review_seconds=90, overridden=i % 8 == 0) for i in range(30)]
        [s] = analyze(log)
        self.assertEqual(s.flags, [])
        self.assertAlmostEqual(s.override_rate, 4 / 30)

    def test_small_samples_not_judged(self):
        log = [entry(model="m", reviewer="a", review_seconds=1) for _ in range(5)]
        self.assertEqual(analyze(log)[0].flags, [])

    def test_unreviewed_adverse_decisions(self):
        log = [entry(model="m", decision="DENY"), entry(model="m", decision="approve"),
               entry(model="m", decision="reject", reviewer="a", review_seconds=60)]
        [s] = analyze(log)
        self.assertEqual((s.adverse, s.adverse_unreviewed), (2, 1))
        self.assertIn("1 adverse decision(s) with no human review", s.flags)

    def test_custom_adverse_list(self):
        [s] = analyze([entry(model="m", decision="suspend")], adverse=["suspend"])
        self.assertEqual(s.adverse_unreviewed, 1)

    def test_models_grouped_and_flagged_first(self):
        log = [entry(model="good", decision="approve")] + [entry(model="bad", decision="deny")]
        self.assertEqual([s.model for s in analyze(log)], ["bad", "good"])

    def test_missing_fields_tolerated(self):
        [s] = analyze([{}, {"data": {}}])
        self.assertEqual((s.model, s.decisions, s.median_review), ("(unspecified)", 2, None))


if __name__ == "__main__":
    unittest.main()
