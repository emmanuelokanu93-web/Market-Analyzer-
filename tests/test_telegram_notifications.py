import unittest
from unittest.mock import Mock, patch

import requests

from notifications.telegram import (
    NotificationError,
    SystemEvent,
    send_system_notification,
)


class TelegramNotificationTests(unittest.TestCase):
    @patch("notifications.telegram.requests.post")
    def test_sends_fixed_system_status_message(self, post):
        response = Mock()
        response.json.return_value = {"ok": True, "result": {"message_id": 1}}
        post.return_value = response

        sent = send_system_notification(
            SystemEvent.DATA_REFRESHED,
            "Observation date: 2026-11-27",
            bot_token="test-token",
            chat_id="12345",
        )

        self.assertTrue(sent)
        args, kwargs = post.call_args
        self.assertIn("/bottest-token/sendMessage", args[0])
        self.assertEqual(kwargs["json"]["chat_id"], "12345")
        self.assertIn("not a trading signal", kwargs["json"]["text"])
        self.assertIn("Reference data refreshed", kwargs["json"]["text"])

    def test_requires_credentials(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(NotificationError):
                send_system_notification(SystemEvent.APP_HEALTH)

    @patch("notifications.telegram.requests.post")
    def test_rejects_unconfirmed_delivery(self, post):
        response = Mock()
        response.json.return_value = {"ok": False}
        post.return_value = response
        with self.assertRaises(NotificationError):
            send_system_notification(
                SystemEvent.APP_HEALTH, bot_token="x", chat_id="y"
            )

    @patch("notifications.telegram.requests.post")
    def test_hides_transport_details(self, post):
        post.side_effect = requests.Timeout("private transport detail")
        with self.assertRaisesRegex(NotificationError, "timed out"):
            send_system_notification(
                SystemEvent.APP_HEALTH, bot_token="x", chat_id="y"
            )


if __name__ == "__main__":
    unittest.main()
