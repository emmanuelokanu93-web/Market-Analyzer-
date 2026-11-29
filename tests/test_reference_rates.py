import unittest
from datetime import datetime, timedelta, timezone

import pandas as pd

from market_data.frankfurter import (
    ReferenceRateError,
    build_cross_rates,
    freshness_label,
    parse_reference_rates,
)


class ReferenceRateTests(unittest.TestCase):
    def setUp(self):
        self.payload = [
            {"date": "2026-11-27", "base": "EUR", "quote": "USD", "rate": 1.20},
            {"date": "2026-11-27", "base": "EUR", "quote": "GBP", "rate": 0.80},
            {"date": "2026-11-27", "base": "EUR", "quote": "JPY", "rate": 180.0},
            {"date": "2026-11-27", "base": "EUR", "quote": "CHF", "rate": 0.93},
            {"date": "2026-11-27", "base": "EUR", "quote": "CAD", "rate": 1.60},
            {"date": "2026-11-27", "base": "EUR", "quote": "AUD", "rate": 1.75},
            {"date": "2026-11-27", "base": "EUR", "quote": "NZD", "rate": 2.00},
        ]

    def test_parse_reference_rates(self):
        result = parse_reference_rates(self.payload)
        self.assertEqual(len(result), 7)
        self.assertEqual(set(result["quote"]), {"USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"})

    def test_cross_rate_math(self):
        rates = parse_reference_rates(self.payload)
        result = build_cross_rates(rates, ("EUR/USD", "USD/GBP", "GBP/USD"))
        values = dict(zip(result["pair"], result["reference_rate"]))
        self.assertAlmostEqual(values["EUR/USD"], 1.20)
        self.assertAlmostEqual(values["USD/GBP"], 0.80 / 1.20)
        self.assertAlmostEqual(values["GBP/USD"], 1.20 / 0.80)

    def test_missing_currency_is_rejected(self):
        with self.assertRaises(ReferenceRateError):
            parse_reference_rates(self.payload[:-1])

    def test_future_date_is_flagged(self):
        future = datetime.now(timezone.utc).date() + timedelta(days=1)
        label, _ = freshness_label(future)
        self.assertEqual(label, "Invalid date")


if __name__ == "__main__":
    unittest.main()
