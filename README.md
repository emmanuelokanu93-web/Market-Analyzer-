# Market Analyzer

A mobile-friendly educational dashboard for historical exchange-rate research and paper-only statistical study.

## Current milestone

- Manually refreshable latest published ECB reference-rate snapshot through the free Frankfurter API (scheduled reference data, not a streaming feed).
- Cross-rate table for all 56 supported quote directions using the latest published snapshot.
- Daily historical ECB reference-rate retrieval through the free Frankfurter API.
- Historical chart for a selected FX pair (3 months, 1 year, 3 years or 5 years).
- Cross-rate derivation for the 28 unique combinations of USD, EUR, GBP, JPY, CHF, CAD, AUD and NZD, in both quote directions.
- Descriptive 20- and 50-observation simple moving averages.
- Descriptive 14-observation RSI.
- 20-observation annualised historical volatility and 20-observation percentage change.
- Plain-language context notes that do not produce buy/sell instructions.
- Historical-series quality audit for duplicate dates, invalid values, future dates and unusually large calendar gaps.
- A paper-only one-step direction-persistence benchmark that measures historical directional accuracy without simulating trades, capital or returns.
- Six-hour caching and validation of dates, positive values, duplicate rows and missing observations.
- CSV exports for the latest reference snapshot and historical indicator dataset.
- Unit tests for latest-data retrieval, provider errors, cross-rate calculations and educational indicators.
- GitHub Actions workflow to run the Python unit-test suite on pushes and pull requests.

## Data limitations

The latest-snapshot panel fetches the newest available ECB reference observations on demand. These are scheduled daily reference observations, not streaming/live bid/ask prices, executable broker quotes, tick data or intraday candles. The ECB says its reference rates are published for information purposes only and strongly discourages their use for transactions.

Gold (XAU/USD) and silver (XAG/USD) remain on the planned watchlist, but this ECB FX adapter does not currently provide verified metal observations. They are labelled unavailable rather than populated with estimates.

Intraday/live trading data, actionable buy/sell signals, capital-allocation instructions and broker execution are not part of this educational project.

## Why this project does not promise winning formulas

No technical indicator or model can guarantee continuous wins or maximum gains. Published research finds that apparent historical performance can be affected by data-snooping, market-regime changes, transaction costs and out-of-sample decay. The dashboard therefore presents indicators as descriptive statistics and evaluates a simple benchmark without treating it as a trading strategy.

## Data source

Frankfurter provides a free API without an API key and supports historical time series. This project requests ECB provider observations explicitly.

- World Bank Commodity Markets / Pink Sheet monthly and annual data: https://www.worldbank.org/en/research/commodity-markets
- World Bank Indicators API documentation: https://datahelpdesk.worldbank.org/knowledgebase/articles/889392
- Frankfurter API and time-series documentation: https://frankfurter.dev/
- Frankfurter methodology: https://frankfurter.dev/methodology/
- ECB reference-rate notice: https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html

The ECB publishes reference rates around 16:00 CET on working days, subject to its calendar. The rates are for information purposes, not transactions.

World Bank Pink Sheet metal observations are monthly averages in their published units, not live market quotes or local Nigerian retail prices. The macroeconomic layer uses annual World Development Indicators; publication lag and missing country-years are preserved. Indicator values are descriptive historical context, not forecasts or trading instructions. The dashboard attributes the World Bank as the source and links to its official data pages.

## Run locally

```bash
python -m venv .venv
# Activate the environment
pip install -r requirements.txt
streamlit run app.py
```

## Tests

```bash
python -m unittest discover -s tests -v
```

## Project structure

- `app.py` — Streamlit dashboard
- `config/instruments.py` — supported FX and planned metals watchlist
- `market_data/frankfurter.py` — daily reference-rate retrieval, validation and cross-rate calculations
- `market_data/world_bank_metals.py` — dynamically discovered World Bank monthly gold/silver workbook
- `market_data/world_bank_macro.py` — annual World Bank macroeconomic indicator retrieval
- `intelligence/indicators.py` — descriptive market-context calculations
- `intelligence/data_quality.py` — structural checks for historical observations
- `learning/paper_study.py` — non-trading historical benchmark evaluation
- `risk_management/` — reserved for educational risk concepts; no live execution
- `notifications/` — optional Telegram system-status notifications
- `telegram_paper/` — isolated Telegram signal intake, validation and paper-only replay
- `pages/2_Telegram_Paper_Lab.py` — synthetic-quote Telegram paper lab
- `pages/3_Historical_Signal_Replay.py` — timestamp-safe historical replay and reports

## Safety and scope

This project is for education and statistical research only. It does not provide personalised financial advice, trade recommendations, guaranteed outcomes, capital allocation, broker connectivity or live-money execution. Historical observations are not executable market prices.


## Optional Telegram system notifications

Telegram support is limited to operational notices: successful reference-data refreshes, stale-data warnings, provider errors and basic application status. It does **not** send buy/sell calls, trade setups, price targets or instructions to enter financial positions.

Configure these environment variables in the deployment's secret manager (never commit real values):

- `TELEGRAM_BOT_TOKEN`
- `TELEGRAM_CHAT_ID`

The notification module is opt-in and sends nothing until explicitly called. Missing credentials produce a clear configuration error. Telegram delivery requires network access and a bot chat initiated by the recipient.

## Deployment

See [deployment preparation](DEPLOYMENT.md) for Streamlit hosting, secrets and local smoke-test instructions.

## Telegram paper research module

The optional Telegram Paper Lab archives allowlisted messages and supports controlled, hypothetical analysis. The historical replay page accepts user-supplied OHLC bars and original signal timestamps. It is isolated from the main dashboard and has no broker connection, live-order interface or real-money execution path.

See [Telegram Paper Lab setup](TELEGRAM_PAPER_LAB.md) and [historical replay safeguards](TELEGRAM_HISTORICAL_REPLAY.md). The Telegram polling receiver is a separate local process; deploying the Streamlit dashboard does not start it automatically.

