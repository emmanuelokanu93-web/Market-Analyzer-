from __future__ import annotations

import logging
import os
from datetime import datetime, timezone

from intelligence.data_quality import audit_history_quality
from market_data.frankfurter import (
    ReferenceRateError,
    fetch_reference_rates,
    freshness_label,
)
from notifications.telegram import (
    NotificationError,
    SystemEvent,
    send_system_notification,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("reference-monitor")


def main() -> int:
    """Run a scheduled read-only data-health check; no trading analysis or signals."""
    try:
        rates = fetch_reference_rates()
        latest_date = rates["date"].max()
        label, detail = freshness_label(latest_date)

        # The snapshot contains one row per quote currency. Audit only the USD
        # series so the shared date is not incorrectly treated as a duplicate.
        usd_history = rates.loc[
            rates["quote"] == "USD", ["date", "rate"]
        ].rename(columns={"rate": "reference_rate"})
        quality = audit_history_quality(usd_history)

        quality_pass = quality["status"] == "Structural checks passed"
        status = (
            f"Run time UTC: {datetime.now(timezone.utc).isoformat()} | "
            f"Observation date: {latest_date} | {label}: {detail} | "
            f"Rows: {len(rates)} | Quality: {quality['status']}"
        )
        if quality["issues"] and not quality_pass:
            status += " | Issues: " + "; ".join(quality["issues"][:3])

        logger.info(status)

        if label == "Invalid date":
            event = SystemEvent.PROVIDER_ERROR
        elif label != "Recent reference rate" or not quality_pass:
            event = SystemEvent.DATA_STALE
        else:
            event = SystemEvent.DATA_REFRESHED

        if os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"):
            send_system_notification(event, status)
        else:
            logger.info("Telegram secrets not configured; notification skipped.")

        return 0 if label == "Recent reference rate" and quality_pass else 1

    except (ReferenceRateError, NotificationError) as exc:
        logger.error("Monitoring check failed: %s", exc)
        if os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"):
            try:
                send_system_notification(SystemEvent.PROVIDER_ERROR, str(exc))
            except NotificationError as notify_exc:
                logger.error("Telegram delivery also failed: %s", notify_exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
