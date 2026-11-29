import unittest
from datetime import datetime, timezone, timedelta

from telegram_paper.replay import (
    ReplayDataError, replay_signal, replay_many, replay_comparison, summarise_outcomes,
)
from telegram_paper.signals import parse_signal


BASE = datetime(2025, 1, 2, 10, 0, tzinfo=timezone.utc)


def bar(minutes, open_, high, low, close):
    return {"timestamp": (BASE + timedelta(minutes=minutes)).isoformat(),
            "open": open_, "high": high, "low": low, "close": close}


class HistoricalReplayTests(unittest.TestCase):
    def setUp(self):
        self.buy = parse_signal("BUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000")
        self.sell = parse_signal("SELL EUR/USD ENTRY 1.0800 SL 1.0900 TP 1.0600")

    def test_entry_uses_first_bar_strictly_after_signal(self):
        signal_at = BASE + timedelta(minutes=1)
        result = replay_signal(self.buy, signal_at, [
            bar(0, 1.08, 1.20, 1.00, 1.08),  # before signal: must be ignored
            bar(2, 1.081, 1.09, 1.075, 1.085),
            bar(3, 1.085, 1.101, 1.08, 1.10),
        ])
        self.assertEqual(result.status, "TARGET_REACHED")
        self.assertEqual(result.entry_price, 1.081)
        self.assertEqual(result.bars_observed, 1)

    def test_signal_at_bar_open_does_not_enter_that_bar(self):
        result = replay_signal(self.buy, BASE, [
            bar(0, 1.08, 1.20, 1.00, 1.08),
            bar(1, 1.081, 1.09, 1.075, 1.085),
            bar(2, 1.085, 1.101, 1.08, 1.10),
        ])
        self.assertEqual(result.entry_price, 1.081)
        self.assertEqual(result.status, "TARGET_REACHED")

    def test_both_levels_in_same_bar_are_ambiguous(self):
        result = replay_signal(self.buy, BASE, [
            bar(1, 1.08, 1.09, 1.075, 1.08),
            bar(2, 1.08, 1.101, 1.069, 1.08),
        ])
        self.assertEqual(result.status, "AMBIGUOUS_BAR")
        self.assertIsNone(result.net_return_pct)

    def test_sell_stop_is_detected(self):
        result = replay_signal(self.sell, BASE, [
            bar(1, 1.08, 1.085, 1.075, 1.08),
            bar(2, 1.08, 1.091, 1.07, 1.085),
        ])
        self.assertEqual(result.status, "STOP_REACHED")
        self.assertLess(result.net_return_pct, 0)

    def test_missing_followup_is_not_counted_as_result(self):
        result = replay_signal(self.buy, BASE, [bar(1, 1.08, 1.09, 1.075, 1.08)])
        self.assertEqual(result.status, "INSUFFICIENT_FOLLOWUP")
        self.assertIsNone(result.net_return_pct)

    def test_timezone_is_required(self):
        with self.assertRaises(ReplayDataError):
            replay_signal(self.buy, "2025-01-02T10:00:00", [bar(1, 1.08, 1.09, 1.075, 1.08)])

    def test_duplicate_and_unsorted_bars_are_rejected(self):
        with self.assertRaises(ReplayDataError):
            replay_signal(self.buy, BASE, [bar(1, 1.08, 1.09, 1.075, 1.08),
                                           bar(1, 1.08, 1.09, 1.075, 1.08)])
        with self.assertRaises(ReplayDataError):
            replay_signal(self.buy, BASE, [bar(2, 1.08, 1.09, 1.075, 1.08),
                                           bar(1, 1.08, 1.09, 1.075, 1.08)])

    def test_assumed_cost_is_deducted_and_summary_denominator_is_explicit(self):
        result = replay_signal(self.buy, BASE, [
            bar(1, 1.08, 1.09, 1.075, 1.08),
            bar(2, 1.08, 1.101, 1.08, 1.10),
        ], assumed_cost_bps=2)
        self.assertAlmostEqual(result.assumed_cost_pct, 0.02)
        summary = summarise_outcomes([result])
        self.assertEqual(summary["signals_total"], 1)
        self.assertEqual(summary["measured_outcomes"], 1)
        self.assertEqual(summary["wins"], 1)

    def test_provider_and_independent_directions_are_replayed_separately(self):
        result = replay_comparison(self.buy, "SELL", BASE, [
            bar(1, 1.08, 1.09, 1.075, 1.08),
            bar(2, 1.08, 1.101, 1.069, 1.08),
        ])
        self.assertFalse(result.directions_agree)
        self.assertTrue(result.comparison_only)
        self.assertEqual(result.provider_path.status, "AMBIGUOUS_BAR")
        self.assertEqual(result.independent_path.status, "AMBIGUOUS_BAR")

    def test_missing_symbol_data_is_reported(self):
        result = replay_many([(self.buy, BASE)], {})
        self.assertEqual(result[0].status, "MISSING_SYMBOL_DATA")
        self.assertEqual(summarise_outcomes(result)["measured_outcomes"], 0)


if __name__ == "__main__":
    unittest.main()
