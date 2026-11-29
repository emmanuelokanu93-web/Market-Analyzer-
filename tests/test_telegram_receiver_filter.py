import unittest

from telegram_paper.telegram_receiver import filter_allowed_update


class TelegramAllowlistTests(unittest.TestCase):
    def test_keeps_only_allowlisted_group_or_channel_messages(self):
        update = {
            "update_id": 101,
            "message": {"message_id": 1, "chat": {"id": -1001}, "text": "BUY EUR/USD"},
            "channel_post": {"message_id": 2, "chat": {"id": -2002}, "text": "SELL GBP/USD"},
        }
        filtered = filter_allowed_update(update, {"-2002"})
        self.assertEqual(filtered, {
            "update_id": 101,
            "channel_post": update["channel_post"],
        })

    def test_discards_updates_from_unapproved_chats(self):
        update = {
            "update_id": 102,
            "message": {"message_id": 3, "chat": {"id": -3003}, "text": "BUY EUR/USD"},
        }
        self.assertIsNone(filter_allowed_update(update, {"-4004"}))

    def test_empty_allowlist_discards_every_message(self):
        update = {
            "update_id": 103,
            "channel_post": {"message_id": 4, "chat": {"id": -5005}, "text": "SELL GBP/USD"},
        }
        self.assertIsNone(filter_allowed_update(update, set()))


if __name__ == "__main__":
    unittest.main()
