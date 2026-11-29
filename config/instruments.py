CURRENCIES = ("USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD")

# Include both quote directions: 56 directed symbols representing 28 unique pairs.
FX_PAIRS = tuple(
    f"{base}/{quote}"
    for i, base in enumerate(CURRENCIES)
    for quote in CURRENCIES[i + 1 :]
) + tuple(
    f"{quote}/{base}"
    for i, base in enumerate(CURRENCIES)
    for quote in CURRENCIES[i + 1 :]
)

INSTRUMENTS = FX_PAIRS + ("XAU/USD", "XAG/USD")
