import unittest
from datetime import date, timedelta

import pandas as pd

from intelligence.data_quality import audit_history_quality


class DataQualityTests(unittest.TestCase):
    def test_clean_daily_series_passes(self):
        today = date.today()
        frame = pd.DataFrame({
            "date": [today - timedelta(days=2), today - timedelta(days=1), today],
            "reference_rate": [1.1, 1.2, 1.15],
        })
        report = audit_history_quality(frame)
        self.assertEqual(report["status"], "Structural checks passed")
        self.assertEqual(report["observations"], 3)
        self.assertEqual(report["duplicate_dates"], 0)
        self.assertEqual(report["invalid_values"], 0)

    def test_duplicate_dates_and_invalid_values_are_flagged(self):
        today = date.today()
        frame = pd.DataFrame({
            "date": [today, today, today + timedelta(days=1)],
            "reference_rate": [1.1, 1.2, 0],
        })
        report = audit_history_quality(frame)
        self.assertEqual(report["status"], "Review required")
        self.assertGreater(report["duplicate_dates"], 0)
        self.assertGreater(report["invalid_values"], 0)
        self.assertGreater(report["future_dates"], 0)

    def test_empty_history_is_unavailable(self):
        report = audit_history_quality(pd.DataFrame(columns=["date", "reference_rate"]))
        self.assertEqual(report["status"], "Unavailable")
        self.assertEqual(report["observations"], 0)

    def test_large_calendar_gap_is_flagged(self):
        today = date.today()
        frame = pd.DataFrame({
            "date": [today - timedelta(days=20), today],
            "reference_rate": [1.1, 1.2],
        })
        report = audit_history_quality(frame)
        self.assertTrue(any("largest gap" in issue for issue in report["issues"]))


if __name__ == "__main__":
    unittest.main()
