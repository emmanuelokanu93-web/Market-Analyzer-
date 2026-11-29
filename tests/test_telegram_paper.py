import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from telegram_paper.engine import PaperQuote, evaluate_for_paper
from telegram_paper.compare import compare_paper_paths
from telegram_paper.signals import SignalParseError, parse_signal
from telegram_paper.storage import list_events
from telegram_paper.telegram_receiver import extract_telegram_messages, process_update

class SignalParserTests(unittest.TestCase):
    def test_structured_signal(self):
        signal = parse_signal('{"symbol":"EURUSD","side":"BUY","entry":1.08,"sl":1.07,"tp":1.10,"probability":72}')
        self.assertEqual(signal.symbol, "EURUSD")
        self.assertAlmostEqual(signal.provider_probability, 0.72)
        self.assertEqual(signal.format_type, "structured")
    def test_free_text_signal(self):
        signal = parse_signal("SELL GBP/USD ENTRY 1.2700 SL 1.2800 TP 1.2500 PROB 65%")
        self.assertEqual(signal.symbol, "GBPUSD")
        self.assertAlmostEqual(signal.provider_probability, 0.65)
        self.assertEqual(signal.format_type, "free_text")

    def test_buy_prefix_does_not_get_parsed_as_currency_pair(self):
        signal = parse_signal("BUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000")
        self.assertEqual(signal.symbol, "EURUSD")
        self.assertEqual(signal.side, "BUY")

    def test_provider_and_independent_paths_are_compared_separately(self):
        provider = parse_signal("BUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000")
        quote = PaperQuote("EURUSD", 1.0800, 1.0802, datetime.now(timezone.utc))
        comparison = compare_paper_paths(provider, "SELL", quote)
        self.assertFalse(comparison.directions_agree)
        self.assertEqual(comparison.provider_path.status, "SIMULATED")
        self.assertEqual(comparison.independent_path.status, "SIMULATED")
        self.assertTrue(comparison.comparison_only)

    def test_invalid_direction_rejected(self):
        with self.assertRaises(SignalParseError):
            parse_signal('{"symbol":"EURUSD","side":"HOLD"}')

class PaperEngineTests(unittest.TestCase):
    def setUp(self):
        self.signal = parse_signal("BUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000")
        self.quote = PaperQuote("EURUSD", 1.0800, 1.0802, datetime.now(timezone.utc))
    def test_synthetic_quote_is_simulated(self):
        result = evaluate_for_paper(self.signal, self.quote)
        self.assertEqual(result.status, "SIMULATED")
        self.assertTrue(result.paper_only)
        self.assertEqual(result.simulated_units, 1000.0)
    def test_non_synthetic_quote_is_rejected(self):
        quote = PaperQuote("EURUSD", 1.08, 1.0802, datetime.now(timezone.utc), "external", False)
        self.assertEqual(evaluate_for_paper(self.signal, quote).status, "REJECTED")
    def test_wrong_symbol_is_rejected(self):
        quote = PaperQuote("GBPUSD", 1.08, 1.0802, datetime.now(timezone.utc))
        self.assertEqual(evaluate_for_paper(self.signal, quote).status, "REJECTED")
    def test_invalid_buy_stop_is_rejected(self):
        signal = parse_signal("BUY EUR/USD ENTRY 1.0800 SL 1.0900 TP 1.1000")
        self.assertEqual(evaluate_for_paper(signal, self.quote).status, "REJECTED")

class TelegramIntakeTests(unittest.TestCase):
    def test_channel_and_group_messages_are_extracted(self):
        update = {"message": {"message_id": 3, "chat": {"id": -1}, "text": "BUY EUR/USD"},
                  "channel_post": {"message_id": 4, "chat": {"id": -2}, "text": "SELL GBP/USD"}}
        messages = extract_telegram_messages(update)
        self.assertEqual({item["kind"] for item in messages}, {"channel", "group_or_private"})
    def test_duplicate_message_is_not_inserted_twice(self):
        with tempfile.TemporaryDirectory() as directory:
            db = str(Path(directory) / "paper.sqlite3")
            update = {"message": {"message_id": 10, "chat": {"id": -123},
                                  "text": "BUY EUR/USD SL 1.0700 TP 1.1000"}}
            self.assertEqual(process_update(update, db), 1)
            self.assertEqual(process_update(update, db), 0)
            self.assertEqual(len(list_events(db_path=db)), 1)

if __name__ == "__main__":
    unittest.main()
