import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from src.conversation_memory import (
    ConversationMemory,
    RecentConversationMemory,
    daily_cycle_key,
    next_daily_reset,
    summarize_question,
)


LOCAL_TZ = timezone(timedelta(hours=-3))


class ConversationMemoryTests(unittest.TestCase):
    def test_daily_cycle_changes_at_three_local_time(self):
        before_reset = datetime(2026, 12, 15, 2, 59, tzinfo=LOCAL_TZ)
        at_reset = datetime(2026, 12, 15, 3, 0, tzinfo=LOCAL_TZ)

        self.assertEqual(daily_cycle_key(before_reset), "2026-12-14")
        self.assertEqual(daily_cycle_key(at_reset), "2026-12-15")
        self.assertEqual(
            next_daily_reset(before_reset),
            datetime(2026, 12, 15, 3, 0, tzinfo=LOCAL_TZ),
        )
        self.assertEqual(
            next_daily_reset(at_reset),
            datetime(2026, 12, 16, 3, 0, tzinfo=LOCAL_TZ),
        )

    def test_summary_survives_restart_and_isolated_by_user_and_channel(self):
        before_reset = datetime(2026, 12, 15, 2, 59, tzinfo=LOCAL_TZ)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "memory.sqlite3"
            first_process = ConversationMemory(path)
            first_process.remember(
                100,
                200,
                "Qual o meta atual do MLBB?",
                before_reset,
            )
            first_process.close()

            next_process = ConversationMemory(path)
            try:
                self.assertEqual(
                    next_process.get(100, 200, before_reset),
                    "meta mlbb",
                )
                self.assertIsNone(next_process.get(100, 201, before_reset))
                self.assertIsNone(next_process.get(101, 200, before_reset))
            finally:
                next_process.close()

    def test_context_is_removed_at_three_and_a_new_cycle_starts_empty(self):
        before_reset = datetime(2026, 12, 15, 2, 59, tzinfo=LOCAL_TZ)
        at_reset = datetime(2026, 12, 15, 3, 0, tzinfo=LOCAL_TZ)
        memory = ConversationMemory(":memory:")
        try:
            memory.remember(1, 2, "Qual o meta atual do MLBB?", before_reset)
            self.assertEqual(memory.get(1, 2, before_reset), "meta mlbb")
            self.assertIsNone(memory.get(1, 2, at_reset))
            memory.remember(1, 2, "Qual o win rate da Masha?", at_reset)
            self.assertEqual(memory.get(1, 2, at_reset), "win rate masha")
        finally:
            memory.close()

    def test_sensitive_details_are_not_saved_in_the_daily_summary(self):
        for question in (
            "Minha senha é exemplo123",
            "Meu telefone é +55 11 99999-0000",
            "Meu endereço é Rua Exemplo",
            "Confira https://example.com",
        ):
            with self.subTest(question=question):
                self.assertIsNone(summarize_question(question))

    def test_followup_words_do_not_overwrite_the_previous_topic(self):
        self.assertIsNone(summarize_question("Mais detalhes, por favor"))

    def test_recent_history_is_per_user_and_expires_after_the_active_window(self):
        memory = RecentConversationMemory(ttl_seconds=600, max_turns=3)
        with patch("src.conversation_memory.time.monotonic", side_effect=[10, 10, 10, 10, 611]):
            memory.remember_turn(
                (10, 20),
                "Qual o meta do MLBB?",
                "O meta usa dados atuais.",
            )
            memory.remember_turn(
                (10, 21),
                "Qual o win rate da Masha?",
                "A taxa atual é esta.",
            )
            self.assertEqual(len(memory.get_turns((10, 20))), 1)
            self.assertEqual(len(memory.get_turns((10, 21))), 1)
            self.assertEqual(memory.get_turns((10, 20)), ())

    def test_recent_history_keeps_only_the_last_six_user_and_bot_turns(self):
        memory = RecentConversationMemory(ttl_seconds=600, max_turns=6)
        for index in range(8):
            memory.remember_turn(
                (10, 20),
                f"Quero conversar sobre assunto {index}",
                f"Resposta {index}",
            )

        turns = memory.get_turns((10, 20))
        self.assertEqual(len(turns), 6)
        self.assertEqual(turns[0].question, "Quero conversar sobre assunto 2")
        self.assertEqual(turns[-1].answer, "Resposta 7")

    def test_recent_history_keeps_short_safe_turns_for_answer_recall(self):
        memory = RecentConversationMemory()
        memory.remember_turn(
            (10, 20),
            "Oi",
            "E aí! Como posso ajudar?",
        )

        turns = memory.get_turns((10, 20))
        self.assertEqual(len(turns), 1)
        self.assertEqual(turns[0].answer, "E aí! Como posso ajudar?")

    def test_recent_history_does_not_store_sensitive_content(self):
        memory = RecentConversationMemory()
        memory.remember_turn(
            (10, 20),
            "My password is example123",
            "I will not repeat it.",
        )
        self.assertEqual(memory.get_turns((10, 20)), ())

    def test_joke_punchline_state_is_scoped_to_user_and_expires(self):
        memory = RecentConversationMemory(ttl_seconds=600)
        with patch(
            "src.conversation_memory.time.monotonic",
            side_effect=[10, 10, 10, 10, 20, 621],
        ):
            memory.set_awaiting_joke_punchline((10, 20))
            self.assertTrue(memory.is_awaiting_joke_punchline((10, 20)))
            self.assertFalse(memory.is_awaiting_joke_punchline((10, 21)))
            self.assertTrue(memory.consume_awaiting_joke_punchline((10, 20)))
            memory.set_awaiting_joke_punchline((10, 20))
            self.assertFalse(memory.is_awaiting_joke_punchline((10, 20)))


if __name__ == "__main__":
    unittest.main()
