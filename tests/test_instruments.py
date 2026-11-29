import unittest

from config.instruments import FX_PAIRS, INSTRUMENTS


class InstrumentTests(unittest.TestCase):
    def test_fx_pair_count_and_uniqueness(self):
        self.assertEqual(len(FX_PAIRS), 56)
        self.assertEqual(len(set(FX_PAIRS)), 56)

    def test_each_pair_has_reverse_direction(self):
        pairs = set(FX_PAIRS)
        for pair in pairs:
            base, quote = pair.split("/")
            self.assertIn(f"{quote}/{base}", pairs)

    def test_metals_remain_in_watchlist(self):
        self.assertIn("XAU/USD", INSTRUMENTS)
        self.assertIn("XAG/USD", INSTRUMENTS)


if __name__ == "__main__":
    unittest.main()
