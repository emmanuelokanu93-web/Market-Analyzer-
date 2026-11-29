import unittest
from datetime import date, timedelta

import pandas as pd

from market_data.frankfurter import (
    ReferenceRateError,
    build_pair_history,
    parse_reference_rates,
)


class HistoricalReferenceTests(unittest.TestCase):
    def setUp(self):
        self.payload = [
            {"date": "2026-11-25", "base": "EUR", "quote": "USD", "rate": 1.10},
            {"date": "2026-11-25", "base": "EUR", "quote": "GBP", "rate": 0.80},
            {"date": "2026-11-26", "base": "EUR", "quote": "USD", "rate": 1.12},
            {"date": "2026-11-26", "base": "EUR", "quote": "GBP", "rate": 0.82},
        ]

    def test_parse_historical_rows(self):
        result = parse_reference_rates(self.payload)
        self.assertEqual(len(result), 2)
        self.assertEqual(set(result["quote"]), {"USD", "GBP"})

    def test_build_cross_pair_history(self):
        raw = pd.DataFrame(self.payload)
        raw["date"] = pd.to_datetime(raw["date"]).dt.date
        raw["rate"] = pd.to_numeric(raw["rate"])
        result = build_pair_history(raw, "USD/GBP")
        self.assertEqual(len(result), 2)
        self.assertAlmostEqual(result.iloc[0]["reference_rate"], 0.80 / 1.10)
        self.assertAlmostEqual(result.iloc[1]["reference_rate"], 0.82 / 1.12)

    def test_invalid_pair_is_rejected(self):
        raw = pd.DataFrame(self.payload)
        raw["date"] = pd.to_datetime(raw["date"]).dt.date
        with self.assertRaises(ReferenceRateError):
            build_pair_history(raw, "ABC/XYZ")


if __name__ == "__main__":
    unittest.main()
