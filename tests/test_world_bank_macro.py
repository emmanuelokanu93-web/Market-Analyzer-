import unittest
from unittest.mock import Mock, patch

from market_data.world_bank_macro import (
    MacroDataError,
    fetch_macro_history,
    parse_indicator_response,
)


class WorldBankMacroTests(unittest.TestCase):
    def test_parses_valid_indicator_observations(self):
        payload = [
            {"page": 1, "pages": 1},
            [
                {
                    "date": "2023",
                    "value": 4.1,
                    "countryiso3code": "USA",
                    "country": {"value": "United States"},
                },
                {
                    "date": "2022",
                    "value": None,
                    "countryiso3code": "USA",
                    "country": {"value": "United States"},
                },
            ],
        ]
        result = parse_indicator_response(payload, "NY.GDP.MKTP.KD.ZG")
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["year"], 2023)
        self.assertEqual(result.iloc[0]["value"], 4.1)

    def test_rejects_unexpected_response(self):
        with self.assertRaises(MacroDataError):
            parse_indicator_response({"error": "bad"}, "FP.CPI.TOTL.ZG")

    @patch("market_data.world_bank_macro.requests.get")
    def test_fetches_multiple_indicators_and_countries(self, get):
        def response_for(url, **kwargs):
            indicator = url.rsplit("/", 1)[-1]
            response = Mock()
            response.raise_for_status.return_value = None
            response.json.return_value = [
                {"page": 1, "pages": 1},
                [{
                    "date": "2023",
                    "value": 3.2,
                    "countryiso3code": "USA",
                    "country": {"value": "United States"},
                }],
            ]
            return response
        get.side_effect = response_for
        result = fetch_macro_history(
            countries=("USA",),
            start_year=2020,
            end_year=2023,
            indicators={"FP.CPI.TOTL.ZG": "Inflation"},
        )
        self.assertEqual(len(result), 1)
        self.assertEqual(result.iloc[0]["country_code"], "USA")

    def test_rejects_invalid_year_range(self):
        with self.assertRaises(MacroDataError):
            fetch_macro_history(start_year=2030, end_year=2020)


if __name__ == "__main__":
    unittest.main()
