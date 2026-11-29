import unittest
import pandas as pd

from intelligence.indicators import add_context_indicators, describe_context
from learning.paper_study import evaluate_persistence_baseline


class EducationalAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.history = pd.DataFrame({
            "date": pd.date_range("2026-01-01", periods=80, freq="B").date,
            "reference_rate": [1.0 + i * 0.001 + (0.002 if i % 3 == 0 else 0) for i in range(80)],
        })

    def test_indicators_are_calculated(self):
        result = add_context_indicators(self.history)
        self.assertIn("sma_20", result.columns)
        self.assertIn("sma_50", result.columns)
        self.assertIn("rsi_14", result.columns)
        self.assertIn("volatility_20d_annualized_pct", result.columns)
        self.assertTrue(pd.notna(result.iloc[-1]["sma_50"]))

    def test_flat_series_rsi_is_neutral(self):
        flat = self.history.copy()
        flat["reference_rate"] = 1.25
        result = add_context_indicators(flat)
        self.assertEqual(result.iloc[-1]["rsi_14"], 50)

    def test_context_contains_no_trade_recommendation(self):
        result = add_context_indicators(self.history)
        notes = " ".join(describe_context(result)).lower()
        self.assertNotIn("buy", notes)
        self.assertNotIn("sell", notes)

    def test_paper_benchmark_has_no_capital_outputs(self):
        result = evaluate_persistence_baseline(self.history)
        self.assertGreater(result["observations"], 0)
        self.assertIn("directional_accuracy_pct", result)
        self.assertNotIn("capital", result)
        self.assertNotIn("profit", result)


if __name__ == "__main__":
    unittest.main()
