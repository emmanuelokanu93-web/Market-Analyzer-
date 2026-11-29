import unittest
import pandas as pd

from market_data.frankfurter import ReferenceRateError, build_pair_history


class HistoricalReferenceTests(unittest.TestCase):
    def setUp(self):
        self.raw = pd.DataFrame([
            {"date": pd.Timestamp("2026-11-25").date(), "base": "EUR", "quote": "USD", "rate": 1.10},
            {"date": pd.Timestamp("2026-11-25").date(), "base": "EUR", "quote": "GBP", "rate": 0.80},
            {"date": pd.Timestamp("2026-11-26").date(), "base": "EUR", "quote": "USD", "rate": 1.12},
            {"date": pd.Timestamp("2026-11-26").date(), "base": "EUR", "quote": "GBP", "rate": 0.82},
        ])

    def test_build_cross_pair_history(self):
        result = build_pair_history(self.raw, "USD/GBP")
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result.iloc[0]["reference_rate"], 0.80 / 1.10)
        self.assertAlmostEqual(result.iloc[1]["reference_rate"], 0.82 / 1.12)

    def test_eur_base_history(self):
        result = build_pair_history(self.raw, "EUR/USD")
        self.assertAlmostEqual(result.iloc[0]["reference_rate"], 1.10)

    def test_invalid_pair_is_rejected(self):
        with self.assertRaises(ReferenceRateError):
            build_pair_history(self.raw, "ABC/XYZ")


if __name__ == "__main__":
    unittest.main()
