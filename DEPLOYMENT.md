# Deployment preparation

## Recommended first host

Use Streamlit Community Cloud for the existing Streamlit application. It can deploy directly from this public GitHub repository and install dependencies from the root `requirements.txt`.

1. Push or merge the reviewed feature branch to the intended deployment branch.
2. In Streamlit Community Cloud, create an app from this repository.
3. Select the deployment branch and set the main file path to `app.py`.
4. Deploy. The multipage navigation discovers pages in `pages/` automatically.
5. Check app logs and verify FX, metals and macro panels independently.

Do not deploy from an unreviewed branch as the production app. PR #3 should remain a draft until the owner reviews and approves the integrated changes.

## Optional Telegram system notifications

Notifications are disabled unless both values are configured. In the hosting provider's Secrets panel, add:

```toml
TELEGRAM_BOT_TOKEN = "your-private-bot-token"
TELEGRAM_CHAT_ID = "your-private-chat-id"
```

The application reads Streamlit secrets first and falls back to local environment variables. Never commit actual credentials to GitHub, paste them into source files, or expose them in logs. Rotate any token that has been disclosed.

## Telegram signal intake is separate

The Telegram Paper Lab receiver is a separate polling process started locally with:

```bash
python -m telegram_paper.telegram_receiver
```

It requires `TELEGRAM_BOT_TOKEN` and an explicit `TELEGRAM_ALLOWED_CHAT_IDS` allowlist. The Streamlit deployment does not start this process. Do not run a polling worker in the web app process. The SQLite intake database is local/ephemeral on many app hosts; do not assume it is durable after restarts or redeployments.

## Automated deployment checks

GitHub Actions runs the full Python test suite, Telegram paper tests, the World Bank source integration check, and a Streamlit startup/health-endpoint smoke test. Treat a failed check as a deployment blocker and review its job logs before proceeding.

## Local smoke test

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run app.py
```

Open the app and check the FX snapshot/chart, gold/silver and macro panels, Telegram Paper Lab, Historical Signal Replay, CSV exports, and startup without optional Telegram secrets.

## Data and security boundaries

- Frankfurter/ECB values are daily reference observations, not executable or streaming prices.
- World Bank metals data are monthly averages; macro indicators are annual and publication-lagged.
- Historical replay requires separately supplied timezone-aware OHLC bars and archived signal timestamps.
- The replay module is hypothetical and paper-only. It has no broker connection or live-order route.
- No paid API or subscription is required by the current application. External message delivery occurs only if optional credentials are configured and the relevant UI action is invoked.
- Do not add real credentials to the repository. Review dependency updates and deployment logs before making the app public.
