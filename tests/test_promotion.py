import unittest

from src.promotion import (
    IMPERIUM_SITE_URL,
    PROMOTION_MESSAGE_COUNT,
    PROMOTION_MESSAGES,
    PromotionQueueState,
    get_promotion_message,
    parse_partner_entry,
)
from src.rank_online import RANK_PAGE_URL


class PromotionTests(unittest.TestCase):
    def test_builds_one_thousand_unique_ready_to_send_messages(self):
        self.assertEqual(len(PROMOTION_MESSAGES), PROMOTION_MESSAGE_COUNT)
        self.assertEqual(len(set(PROMOTION_MESSAGES)), PROMOTION_MESSAGE_COUNT)
        hero_messages = [
            message
            for message in PROMOTION_MESSAGES
            if "Confira o ranking oficial" in message
        ]
        general_messages = [
            message for message in PROMOTION_MESSAGES if message not in hero_messages
        ]
        self.assertEqual(len(hero_messages), 50)
        self.assertTrue(
            all(RANK_PAGE_URL in message and IMPERIUM_SITE_URL not in message
                for message in hero_messages)
        )
        self.assertTrue(
            all(IMPERIUM_SITE_URL in message and RANK_PAGE_URL not in message
                for message in general_messages)
        )

    def test_partner_entries_require_explicit_supported_format_and_https(self):
        self.assertEqual(
            parse_partner_entry(
                "Canal Exemplo | influencer | https://example.com | Dicas de MLBB"
            ).name,
            "Canal Exemplo",
        )
        self.assertEqual(
            parse_partner_entry(
                "Servidor Exemplo | servidor | https://discord.gg/example | Comunidade"
            ).kind,
            "servidor",
        )
        for invalid in (
            "Canal Exemplo | influencer | http://example.com | Dicas",
            "Canal | outro | https://example.com | Dicas",
            "@everyone | servidor | https://example.com | Dicas",
            "Canal sem separadores",
        ):
            with self.subTest(invalid=invalid):
                self.assertIsNone(parse_partner_entry(invalid))

    def test_partner_promotions_only_use_validated_partner_data(self):
        partner = parse_partner_entry(
            "Canal MLBB | influencer | https://example.com | Dicas e partidas"
        )
        message = get_promotion_message(1, (partner,))
        self.assertIn("Canal MLBB", message)
        self.assertIn("https://example.com", message)
        self.assertIn(RANK_PAGE_URL, message)

    def test_persistent_queue_alternates_role_mentions_and_wraps(self):
        queue = PromotionQueueState(":memory:")
        try:
            index, ping_next, last_sent = queue.get_state()
            self.assertEqual((index, ping_next, last_sent), (0, True, None))

            queue.record_sent(sent_at=1000)
            self.assertEqual(queue.get_state(), (1, False, 1000))
            queue.record_sent(sent_at=2000)
            self.assertEqual(queue.get_state(), (2, True, 2000))

            for _ in range(PROMOTION_MESSAGE_COUNT - 2):
                queue.record_sent(sent_at=3000)
            self.assertEqual(queue.get_state()[0], 0)
        finally:
            queue.close()


if __name__ == "__main__":
    unittest.main()
