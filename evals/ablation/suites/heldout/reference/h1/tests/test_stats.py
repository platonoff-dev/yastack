import unittest

from hits.filters import is_bot, strip_query
from hits.stats import mean, percentile


class PercentileTest(unittest.TestCase):
    def test_median_of_odd_count(self):
        self.assertEqual(percentile([30, 10, 50, 20, 40], 50), 30)

    def test_single_value(self):
        self.assertEqual(percentile([7], 50), 7)
        self.assertEqual(percentile([7], 99), 7)

    def test_high_percentile_of_small_sample(self):
        self.assertEqual(percentile([10, 20, 30], 95), 30)

    def test_nearest_rank_when_rank_is_whole(self):
        self.assertEqual(percentile([10, 20, 30, 40], 50), 20)
        self.assertEqual(percentile(range(1, 21), 95), 19)
        self.assertEqual(percentile(range(1, 101), 99), 99)


class MeanTest(unittest.TestCase):
    def test_rounds_to_whole_milliseconds(self):
        self.assertEqual(mean([10, 11, 11]), 11)


class FilterTest(unittest.TestCase):
    def test_bots(self):
        self.assertTrue(is_bot("Mozilla/5.0 (compatible; Googlebot/2.1)"))
        self.assertTrue(is_bot("Baiduspider"))
        self.assertTrue(is_bot("SiteCrawler/1.0"))
        self.assertFalse(is_bot("Mozilla/5.0 (X11; Linux x86_64) Firefox/132.0"))

    def test_strip_query(self):
        self.assertEqual(strip_query("/cart?id=7"), "/cart")
        self.assertEqual(strip_query("/cart"), "/cart")


if __name__ == "__main__":
    unittest.main()
