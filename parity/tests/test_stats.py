import unittest

from parity.stats import compare_rates, fisher_exact, two_proportion_z, wilson_interval


class StatsTest(unittest.TestCase):
    def test_wilson_matches_reference_values(self):
        lo, hi = wilson_interval(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=4)
        self.assertAlmostEqual(hi, 0.7634, places=4)
        self.assertEqual(wilson_interval(0, 0), (0.0, 0.0))

    def test_z_test(self):
        self.assertAlmostEqual(two_proportion_z(50, 100, 30, 100), 0.003892, places=5)  # z = 2.887
        self.assertEqual(two_proportion_z(0, 10, 0, 10), 1.0)

    def test_fisher_matches_scipy(self):
        # scipy.stats.fisher_exact([[8, 2], [1, 5]]) -> p = 0.034965...
        self.assertAlmostEqual(fisher_exact(8, 2, 1, 5), 0.034965, places=5)
        self.assertAlmostEqual(fisher_exact(3, 3, 3, 3), 1.0)

    def test_compare_picks_test_by_sample_size(self):
        self.assertEqual(compare_rates(2, 6, 5, 6)[1], "fisher")
        self.assertEqual(compare_rates(200, 1000, 300, 1000)[1], "z")


if __name__ == "__main__":
    unittest.main()
