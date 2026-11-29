from __future__ import annotations

import os
from enum import Enum

import requests


TELEGRAM_API = "https://api.telegram.org"


class NotificationError(RuntimeError):
    """Safe, user-displayable Telegram delivery error."""


class SystemEvent(str, Enum):
    DATA_REFRESHED = "DATA_REFRESHED"
    DATA_STALE = "DATA_STALE"
    PROVIDER_ERROR = "PROVIDER_ERROR"
    APP_HEALTH = "APP_HEALTH"


_EVENT_TITLES = {
    SystemEvent.DATA_REFRESHED: "Reference data refreshed",
    SystemEvent.DATA_STALE: "Reference data is stale",
    SystemEvent.PROVIDER_ERROR: "Reference data provider issue",
    SystemEvent.APP_HEALTH: "Market Analyzer system status",
}


def send_system_notification(
    event: SystemEvent,
    details: str = "",
    *,
    bot_token: str | None = None,
    chat_id: str | None = None,
    timeout: int = 10,
) -> bool:
    """Send a fixed-category system notice; never emits trading recommendations.

    Credentials are read from environment variables unless explicitly injected
    by tests. Do not put bot tokens in source control or Streamlit page code.
    """
    token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    destination = chat_id or os.getenv("TELEGRAM_CHAT_ID")
    if not token or not destination:
        raise NotificationError(
            "Telegram is not configured. Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID."
        )
    if not isinstance(event, SystemEvent):
        raise NotificationError("Unsupported notification event.")

    safe_details = " ".join(str(details).split())[:500]
    title = _EVENT_TITLES[event]
    message = f"Market Analyzer | {title}"
    if safe_details:
        message += f"\n{safe_details}"
    message += "\nSystem information only — not a trading signal or instruction."

    url = f"{TELEGRAM_API}/bot{token}/sendMessage"
    try:
        response = requests.post(
            url,
            json={"chat_id": destination, "text": message, "disable_web_page_preview": True},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
    except requests.Timeout as exc:
        raise NotificationError("Telegram notification timed out.") from exc
    except requests.RequestException as exc:
        raise NotificationError("Telegram notification could not be delivered.") from exc
    except ValueError as exc:
        raise NotificationError("Telegram returned an unreadable response.") from exc

    if not isinstance(payload, dict) or payload.get("ok") is not True:
        raise NotificationError("Telegram did not confirm notification delivery.")
    return True
