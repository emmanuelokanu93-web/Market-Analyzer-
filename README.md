# Market Analyzer

A modular, mobile-friendly market-data research dashboard for education and paper-only analysis.

## Current status

- Twelve Data REST integration for FX candles.
- Manual refresh only; 60-second application caching prevents repeated clicks from immediately re-requesting the same data.
- Validates provider responses, OHLC values and candle timestamps.
- Displays data freshness and provider errors instead of inventing prices.
- No broker connection, order placement, automated trading or real-money execution.

## Initial watchlist

- Eight currencies: USD, EUR, GBP, JPY, CHF, CAD, AUD and NZD.
- 28 unique combinations, represented in both quote directions (56 directed symbols).
- Gold (XAU/USD) and silver (XAG/USD) remain on the broader roadmap, but are not fetched by the Basic-plan adapter because the provider's current pricing comparison excludes commodity market data from Basic.

## Data provider and free-plan limits

The first adapter uses Twelve Data. Its current individual Basic plan advertises 8 API credits per minute and 800 per day, with real-time forex data for personal/internal use. Plan coverage, limits and licensing can change; verify them before use. The free Basic plan is not licensed for displaying data to outside users or as part of a commercial product. Keep this app private and for personal/internal use unless you obtain the appropriate rights.

Official references:
- https://twelvedata.com/pricing
- https://twelvedata.com/docs
- https://support.twelvedata.com/en/articles/5620512-how-to-create-a-request

The watchlist is not a guarantee that every pair or interval is enabled on a particular account. Provider errors are surfaced without substituting estimated data.

## Configure the API key

1. Review the provider's age, account, plan and data-use terms. Do not bypass eligibility requirements.
2. If eligible, create/use a free Basic account and obtain an API key. Do not enter payment details or select a paid plan for this project.
3. Start the app and enter the key in the sidebar, or set the environment variable `TWELVE_DATA_API_KEY`.
4. Never commit API keys, tokens, or `.streamlit/secrets.toml` to GitHub.

## Run locally

```bash
python -m venv .venv
# Activate the environment
pip install -r requirements.txt
streamlit run app.py
```

## API usage discipline

- One symbol per request; no batch scanning or background polling.
- Manual refresh only.
- 100 candles requested per fetch.
- Cached responses are reused for 60 seconds.
- Provider quota is finite; avoid repeatedly refreshing.
- API key is not written to the repository or application database.

## Safety and data quality

This project is for education and simulation only. It does not provide personalized financial advice, trading recommendations, guaranteed outcomes, or live-money execution. Provider candles may be delayed, incomplete or unavailable. The app labels older data and rejects malformed responses. It does not infer prices when the provider fails.

## Planned modules

- SQLite data history and provenance
- Educational market structure and indicator explanations
- Paper-only outcome evaluation
- Simulated risk controls
- Optional notifications, disabled by default
