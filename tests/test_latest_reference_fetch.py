import unittest
from unittest.mock import Mock, patch

import requests

from market_data.frankfurter import (
    BASE_URL,
    CURRENCIES,
    ReferenceRateError,
    fetch_reference_rates,
)


def valid_payload():
    return [
        {"date": "2026-11-27", "base": "EUR", "quote": quote, "rate": value}
        for quote, value in zip(CURRENCIES, [1.15, 0.86, 180.0, 0.93, 1.61, 1.76, 2.01])
    ]


class LatestReferenceFetchTests(unittest.TestCase):
    @patch("market_data.frankfurter.requests.get")
    def test_fetch_requests_ecb_latest_snapshot(self, mock_get):
        response = Mock()
        response.json.return_value = valid_payload()
        mock_get.return_value = response

        result = fetch_reference_rates()

        mock_get.assert_called_once()
        args, kwargs = mock_get.call_args
        self.assertEqual(args[0], BASE_URL)
        self.assertEqual(kwargs["params"]["base"], "EUR")
        self.assertEqual(kwargs["params"]["quotes"], ",".join(CURRENCIES))
        self.assertEqual(kwargs["params"]["providers"], "ecb")
        self.assertEqual(kwargs["timeout"], 20)
        self.assertEqual(len(result), len(CURRENCIES))

    @patch("market_data.frankfurter.requests.get")
    def test_fetch_rejects_incomplete_latest_snapshot(self, mock_get):
        response = Mock()
        response.json.return_value = valid_payload()[:-1]
        mock_get.return_value = response

        with self.assertRaises(ReferenceRateError):
            fetch_reference_rates()

    @patch("market_data.frankfurter.requests.get", side_effect=requests.Timeout)
    def test_fetch_converts_timeout_to_safe_error(self, mock_get):
        with self.assertRaisesRegex(ReferenceRateError, "timed out"):
            fetch_reference_rates()

    @patch("market_data.frankfurter.requests.get")
    def test_fetch_converts_http_error(self, mock_get):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError(
            response=Mock(status_code=503)
        )
        mock_get.return_value = response

        with self.assertRaisesRegex(ReferenceRateError, "503"):
            fetch_reference_rates()


if __name__ == "__main__":
    unittest.main()
