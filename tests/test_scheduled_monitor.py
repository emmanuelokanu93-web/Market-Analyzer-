import unittest
from unittest.mock import patch
import pandas as pd

from scripts.monitor_reference_data import main


class ScheduledMonitorTests(unittest.TestCase):
    @patch("scripts.monitor_reference_data.fetch_reference_rates")
    @patch("scripts.monitor_reference_data.send_system_notification")
    @patch.dict("os.environ", {"TELEGRAM_BOT_TOKEN": "x", "TELEGRAM_CHAT_ID": "y"})
    def test_valid_reference_data_sends_status(self, send, fetch):
        fetch.return_value = pd.DataFrame({
            "date": [pd.Timestamp.now(tz="UTC").date()] * 7,
            "base": ["EUR"] * 7,
            "quote": ["USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"],
            "rate": [1.1, 0.8, 160, 0.95, 1.5, 1.6, 1.8],
        })
        self.assertEqual(main(), 0)
        send.assert_called_once()

    @patch("scripts.monitor_reference_data.fetch_reference_rates")
    @patch("scripts.monitor_reference_data.send_system_notification")
    def test_provider_error_returns_failure(self, send, fetch):
        from market_data.frankfurter import ReferenceRateError
        fetch.side_effect = ReferenceRateError("provider unavailable")
        with patch.dict("os.environ", {}, clear=True):
            self.assertEqual(main(), 1)
        send.assert_not_called()


if __name__ == "__main__":
    unittest.main()
