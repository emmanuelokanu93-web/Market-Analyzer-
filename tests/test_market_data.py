import unittest
from datetime import datetime, timedelta, timezone

import pandas as pd

from market_data.twelve_data import (
    TwelveDataError,
    freshness_label,
    parse_time_series_payload,
)


class MarketDataValidationTests(unittest.TestCase):
    def test_valid_candles_are_sorted_oldest_first(self):
        payload = {
            "values": [
                {"datetime": "2026-11-29 12:00:00", "open": "1.10", "high": "1.12", "low": "1.09", "close": "1.11"},
                {"datetime": "2026-11-29 11:00:00", "open": "1.08", "high": "1.11", "low": "1.07", "close": "1.10"},
            ]
        }
        result = parse_time_series_payload(payload)
        self.assertEqual(len(result), 2)
        self.assertLess(result.iloc[0]["datetime"], result.iloc[1]["datetime"])

    def test_inconsistent_ohlc_is_rejected(self):
        payload = {
            "values": [
                {"datetime": "2026-11-29 12:00:00", "open": "1.10", "high": "1.05", "low": "1.09", "close": "1.11"}
            ]
        }
        with self.assertRaises(TwelveDataError):
            parse_time_series_payload(payload)

    def test_provider_error_is_not_treated_as_data(self):
        with self.assertRaises(TwelveDataError):
            parse_time_series_payload({"status": "error", "message": "Invalid API key", "code": 401})

    def test_future_timestamp_is_flagged(self):
        future = pd.Timestamp(datetime.now(timezone.utc) + timedelta(hours=1))
        label, _ = freshness_label(future, "1h")
        self.assertEqual(label, "Invalid timestamp")


if __name__ == "__main__":
    unittest.main()
