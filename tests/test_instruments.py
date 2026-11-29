from config.instruments import CURRENCIES, FX_PAIRS, INSTRUMENTS

def test_fx_pair_count_and_uniqueness():
    assert len(FX_PAIRS) == 56
    assert len(set(FX_PAIRS)) == 56

def test_each_currency_pair_has_reverse_direction():
    pairs = set(FX_PAIRS)
    for pair in pairs:
        base, quote = pair.split("/")
        assert f"{quote}/{base}" in pairs

def test_metals_are_included():
    assert "XAU/USD" in INSTRUMENTS
    assert "XAG/USD" in INSTRUMENTS
