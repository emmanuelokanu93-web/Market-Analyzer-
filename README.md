# Market Analyzer

A modular, mobile-friendly educational market-data dashboard.

## Current data integration

The app fetches daily European Central Bank (ECB) reference rates through the free Frankfurter API.

- No API key, subscription or payment details required.
- One request retrieves EUR reference rates for USD, GBP, JPY, CHF, CAD, AUD and NZD.
- The app derives all 28 unique currency crosses and both quote directions (56 directed pairs).
- Responses are validated and cached for six hours.
- The displayed date and source are explicit.

## Important: reference rates are not live trading prices

ECB reference rates are normally published around 16:00 CET on working days. The ECB states that the rates are published for information purposes and strongly discourages using them for transactions.

This integration is therefore suitable for educational currency comparisons and basic reference-rate observation only. It is not a real-time feed, broker quote, bid/ask stream, or intraday candle service. Do not treat the values as executable prices or as a basis for financial decisions.

Gold (XAU/USD) and silver (XAG/USD) remain in the planned market universe but are not supplied by this FX reference-rate integration.

## Why Twelve Data Basic is not used in the dashboard

Twelve Data's current free Basic plan is described as internal non-display usage. Its pricing page also excludes commodity market data from Basic. The app does not display Twelve Data prices under that plan. A future display-data provider would need explicit rights that fit the intended use and the zero-cost constraint.

## Official references

- Frankfurter API: https://frankfurter.dev/
- Frankfurter data license and provider terms: https://frankfurter.dev/license/
- Frankfurter methodology: https://frankfurter.dev/methodology/
- ECB reference-rate methodology: https://data.ecb.europa.eu/methodology/exchange-rates
- ECB reference rates and publication notice: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html
- Twelve Data pricing and plan permissions: https://twelvedata.com/pricing

## Run locally

```bash
python -m venv .venv
# Activate the environment
pip install -r requirements.txt
streamlit run app.py
```

## Architecture

- `app.py` — Streamlit dashboard
- `config/instruments.py` — FX and metals watchlist
- `market_data/frankfurter.py` — daily ECB reference-rate adapter and cross-rate calculations
- `market_data/status.py` — provider status safeguards
- `intelligence/` — future educational analysis components
- `learning/` — future paper-only outcome evaluation
- `risk_management/` — future simulation-only controls
- `notifications/` — optional future notifications

## Testing

Run the standard-library test suite:

```bash
python -m unittest discover -s tests -v
```

## Safety

This project is for education and simulation only. It does not provide personalized financial advice, trading recommendations, guaranteed results, broker connectivity or live-money execution. It does not fabricate missing or stale rates.
