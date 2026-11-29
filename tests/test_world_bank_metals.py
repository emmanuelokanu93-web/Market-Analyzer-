import unittest
from unittest.mock import patch

import pandas as pd

from market_data.world_bank_metals import (
    MetalsDataError,
    discover_monthly_workbook_url,
    parse_monthly_metals_workbook,
)


class WorldBankMetalsTests(unittest.TestCase):
    def test_discovers_current_workbook_from_official_page(self):
        html = '<a href="https://thedocs.worldbank.org/en/doc/example/related/CMO-Historical-Data-Monthly.xlsx">Monthly prices</a>'
        url = discover_monthly_workbook_url(html)
        self.assertTrue(url.startswith("https://thedocs.worldbank.org/"))
        self.assertTrue(url.endswith("CMO-Historical-Data-Monthly.xlsx"))

    def test_rejects_untrusted_workbook_host(self):
        html = '<a href="https://example.com/CMO-Historical-Data-Monthly.xlsx">file</a>'
        with self.assertRaises(MetalsDataError):
            discover_monthly_workbook_url(html)

    @patch("market_data.world_bank_metals.pd.read_excel")
    def test_parses_gold_and_silver_monthly_values(self, read_excel):
        read_excel.return_value = pd.DataFrame([
            ["Metadata", None, None],
            ["Period", "Gold", "Silver"],
            [None, "USD per troy ounce", "USD per troy ounce"],
            ["2024M1", 2030.5, 22.8],
            ["2024M2", 2045.0, 23.1],
        ])
        result = parse_monthly_metals_workbook(b"fixture")
        self.assertEqual(len(result), 4)
        self.assertEqual(set(result["instrument"]), {"XAU", "XAG"})
        self.assertEqual(result["date"].min(), pd.Timestamp("2024-01-01"))
        self.assertEqual(result.loc[result["instrument"] == "XAU", "price_usd"].iloc[0], 2030.5)

    @patch("market_data.world_bank_metals.pd.read_excel")
    def test_missing_columns_are_rejected(self, read_excel):
        read_excel.return_value = pd.DataFrame([["Period", "Copper"], ["2024M1", 4.2]])
        with self.assertRaises(MetalsDataError):
            parse_monthly_metals_workbook(b"fixture")


if __name__ == "__main__":
    unittest.main()
