import unittest
from unittest.mock import Mock

import requests

from market_data.biquote_observations import (
    BiQuoteDataError,
    fetch_live_observations,
    normalize_quote,
)


def quote(**overrides):
    payload = {
        "symbol": "EURUSD",
        "bid": 1.08,
        "ask": 1.0802,
        "mid": 1.0801,
        "spread": 0.0002,
        "timestamp": "2026-11-29T17:00:00Z",
        "quoteAgeSeconds": 2,
        "marketState": "open",
        "stale": False,
        "source": "MT5",
    }
    payload.update(overrides)
    return payload


class BiQuoteObservationTests(unittest.TestCase):
    def test_normalizes_fresh_quote(self):
        row = normalize_quote(quote(), "EURUSD")
        self.assertEqual(row["freshness"], "Fresh")
        self.assertEqual(row["mid"], 1.0801)
        self.assertEqual(row["provider_source"], "MT5")

    def test_closed_market_is_not_labelled_fresh(self):
        row = normalize_quote(
            quote(marketState="closed", quoteAgeSeconds=1200, stale=True),
            "EURUSD",
        )
        self.assertEqual(row["freshness"], "Market closed — last quote")

    def test_old_quote_is_delayed_or_stale(self):
        delayed = normalize_quote(quote(quoteAgeSeconds=90), "EURUSD")
        stale = normalize_quote(quote(quoteAgeSeconds=301), "EURUSD")
        self.assertEqual(delayed["freshness"], "Delayed")
        self.assertEqual(stale["freshness"], "Stale")

    def test_rejects_bad_midpoint(self):
        with self.assertRaises(BiQuoteDataError):
            normalize_quote(quote(mid=1.2), "EURUSD")

    def test_rejects_naive_timestamp(self):
        with self.assertRaises(BiQuoteDataError):
            normalize_quote(quote(timestamp="2026-11-29T17:00:00"), "EURUSD")

    def test_rejects_unsupported_symbol(self):
        with self.assertRaises(BiQuoteDataError):
            fetch_live_observations(["NOTREAL"], http=Mock())

    def test_request_failure_is_reported_without_fabrication(self):
        http = Mock()
        http.get.side_effect = requests.Timeout("timeout")
        rows = fetch_live_observations(["EURUSD"], http=http)
        self.assertEqual(rows[0]["freshness"], "Unavailable")
        self.assertNotIn("mid", rows[0])


if __name__ == "__main__":
    unittest.main()
