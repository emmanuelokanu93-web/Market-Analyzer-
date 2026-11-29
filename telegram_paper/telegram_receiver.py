from __future__ import annotations
import os
import time
from datetime import datetime, timezone
from typing import Any
import requests
from .signals import parse_signal
from .storage import save_signal

class TelegramReceiverError(RuntimeError):
    pass

def extract_telegram_messages(update: dict[str, Any]) -> list[dict[str, str]]:
    """Extract group/supergroup messages and channel posts."""
    output = []
    for key, kind in (("message", "group_or_private"), ("channel_post", "channel")):
        message = update.get(key)
        if not isinstance(message, dict):
            continue
        text = message.get("text") or message.get("caption")
        chat = message.get("chat") or {}
        if isinstance(text, str) and text.strip():
            output.append({"text": text, "kind": kind,
                           "chat_id": str(chat.get("id", "")),
                           "message_id": str(message.get("message_id", ""))})
    return output

def filter_allowed_update(update: dict[str, Any], allowed_chat_ids: set[str]) -> dict[str, Any] | None:
    """Return only allowlisted Telegram chats; discard the update if none match."""
    filtered: dict[str, Any] = {"update_id": update.get("update_id")}
    for key in ("message", "channel_post"):
        item = update.get(key)
        if not isinstance(item, dict):
            continue
        chat_id = str((item.get("chat") or {}).get("id", ""))
        if chat_id in allowed_chat_ids:
            filtered[key] = item
    return filtered if len(filtered) > 1 else None

def process_update(update: dict[str, Any], db_path: str = "data/telegram_paper.sqlite3") -> int:
    """Parse and archive messages. No trading or broker calls exist here."""
    count = 0
    for message in extract_telegram_messages(update):
        try:
            parsed = parse_signal(message["text"])
            parsed_data = {"symbol": parsed.symbol, "side": parsed.side, "entry": parsed.entry,
                           "stop_loss": parsed.stop_loss, "take_profit": parsed.take_profit,
                           "provider_probability": parsed.provider_probability,
                           "format_type": parsed.format_type}
            error = None
        except ValueError as exc:
            parsed_data, error = None, str(exc)
        inserted = save_signal(message["text"], message["kind"],
            datetime.now(timezone.utc).isoformat(), source_chat_id=message["chat_id"],
            source_message_id=message["message_id"], parsed=parsed_data,
            parse_error=error, db_path=db_path)
        count += int(inserted)
    return count

def poll_telegram() -> None:
    """Read Telegram updates with a token kept in the environment, never in Git."""
    token = os.getenv("TELEGRAM_BOT_TOKEN")
    if not token:
        raise TelegramReceiverError("Set TELEGRAM_BOT_TOKEN in the local environment.")
    allowed = {x.strip() for x in os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "").split(",") if x.strip()}
    if not allowed:
        raise TelegramReceiverError("Set TELEGRAM_ALLOWED_CHAT_IDS to an explicit allowlist.")
    endpoint = f"https://api.telegram.org/bot{token}/getUpdates"
    offset = None
    while True:
        try:
            response = requests.get(endpoint, params={"timeout": 25, "offset": offset,
                "allowed_updates": '["message","channel_post"]'}, timeout=35)
            response.raise_for_status()
            payload = response.json()
            if not payload.get("ok"):
                raise TelegramReceiverError("Telegram returned an unsuccessful response.")
            for update in payload.get("result", []):
                offset = int(update["update_id"]) + 1
                filtered = filter_allowed_update(update, allowed)
                if filtered is not None:
                    process_update(filtered)
        except (requests.RequestException, ValueError, KeyError, TelegramReceiverError):
            print("Telegram intake paused after an API, connection, or response error; check local configuration and retry.")
            time.sleep(5)

if __name__ == "__main__":
    poll_telegram()
