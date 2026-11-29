# Telegram Paper Lab

This isolated educational module has no cTrader adapter, broker credentials, live-order methods, or real-money execution path.

## Supported intake
- Telegram group/supergroup messages (message updates).
- Telegram channel posts (channel_post updates).
- Structured JSON and common free-text signal notation.
- Telegram chat/message IDs are stored with a uniqueness constraint to prevent duplicate intake.

## Local setup
Install the existing requirements, then set these environment variables outside source code:
- TELEGRAM_BOT_TOKEN: token created with Telegram's official bot tools.
- TELEGRAM_ALLOWED_CHAT_IDS: comma-separated IDs for the exact groups/channels to read.

Add the bot to each intended group. For channel posts, add it as a channel administrator with only the permissions needed to receive posts. Never publish the token or commit it to Git. Start the receiver from the repository root:

    python -m telegram_paper.telegram_receiver

The receiver stores messages in data/telegram_paper.sqlite3. It only parses and archives messages; it does not create simulated fills automatically.

## Paper simulation
Open the Streamlit multipage app and choose Telegram Signal — Paper Execution Lab. Paste a signal, then supply an explicitly synthetic bid/ask quote to test parsing and validation. The engine uses fixed abstract paper units, not broker lots.

## Timing and probability
The app records nanosecond-resolution software timestamps and monotonic elapsed duration. This is not nanosecond market-data accuracy, price prediction, or broker execution latency. Provider probability is preserved as an unverified claim; it never increases simulated size.

## Current limitations
- No live market/tick feed; the existing ECB adapter remains daily reference data.
- No cTrader connection or broker execution.
- No standard-lot conversion or live account sizing.
- No claim that a signal probability is calibrated or predictive.
- Telegram polling requires a running local process and an explicit chat allowlist.
