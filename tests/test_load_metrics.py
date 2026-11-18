import unittest

from tools.load_metrics import p95, summarize


class LoadMetricsTests(unittest.TestCase):
    def test_uses_nearest_rank_for_small_samples(self):
        self.assertEqual(p95(list(range(1, 21))), 19)
        self.assertEqual(p95([30, 10, 20]), 30)

    def test_empty_measurement_never_passes_as_zero(self):
        with self.assertRaises(ValueError):
            p95([])

    def test_zero_latency_is_valid(self):
        self.assertTrue(summarize([0], [0], [0])["targets_met"])

    def test_exactly_ninety_five_percent_can_meet_processing_target(self):
        result = summarize([500], [800], [5] * 19 + [None])
        self.assertEqual(result["processed_within_5s_fraction"], 0.95)
        self.assertTrue(result["targets_met"])

    def test_missing_or_slow_processing_cannot_be_hidden(self):
        self.assertFalse(summarize([10], [10], [1] * 18 + [None, 6])["targets_met"])
        self.assertFalse(summarize([10], [801], [1])["targets_met"])


if __name__ == "__main__":
    unittest.main()
