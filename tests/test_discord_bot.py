import asyncio
import os
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import discord

from src.jokes import JOKES
from src.discord_bot import (
    DISCORD_MESSAGE_LIMIT,
    create_bot,
    create_mlbb_embed,
    find_wake_word_span,
    is_online_currency_question,
    is_online_mlbb_question,
    main,
    split_discord_message,
)


def create_test_bot():
    return create_bot(
        memory_path=":memory:",
        promotion_state_path=":memory:",
    )


class DiscordBotTests(unittest.TestCase):
    def test_splits_long_responses_without_losing_text(self):
        examples = (
            "Linha de resposta.\n" * 250,
            "x" * (DISCORD_MESSAGE_LIMIT + 500),
        )
        for text in examples:
            with self.subTest(length=len(text)):
                chunks = split_discord_message(text)
                self.assertTrue(all(len(chunk) <= DISCORD_MESSAGE_LIMIT for chunk in chunks))
                self.assertEqual("".join(chunks), text)

    def test_registers_slash_command_and_message_content_intent(self):
        bot = create_test_bot()
        try:
            self.assertIsNotNone(bot.tree.get_command("imperium"))
            self.assertTrue(bot.intents.guilds)
            self.assertTrue(bot.intents.guild_messages)
            self.assertTrue(bot.intents.message_content)
        finally:
            asyncio.run(bot.close())

    def test_main_rejects_control_characters_in_the_bot_token_before_login(self):
        with patch.dict(os.environ, {"DISCORD_BOT_TOKEN": "invalid\r\nvalue"}):
            with patch("src.discord_bot.create_bot") as create_bot:
                with self.assertRaisesRegex(
                    RuntimeError,
                    "contém caracteres de controle",
                ):
                    main()
                create_bot.assert_not_called()

    def test_only_live_rank_and_patch_questions_use_red_embeds(self):
        self.assertTrue(is_online_mlbb_question("Qual o win rate da Masha?"))
        self.assertTrue(is_online_mlbb_question("Quais buffs atuais?"))
        self.assertTrue(is_online_mlbb_question("Masha é boa?"))
        self.assertTrue(is_online_mlbb_question("Combos de Masha"))
        self.assertTrue(is_online_mlbb_question("Lista todos os heróis do MLBB"))
        self.assertFalse(is_online_mlbb_question("Quem é você?"))
        self.assertTrue(is_online_currency_question("Cotação do dólar"))
        self.assertTrue(is_online_currency_question("Cotação do Bitcoin em USD"))
        self.assertFalse(is_online_currency_question("Quem é você?"))

        embed = create_mlbb_embed("Taxas de Masha.")
        self.assertEqual(embed.title, "imperium z")
        self.assertEqual(embed.footer.text, "imperiumz")
        self.assertEqual(embed.color, discord.Color.red())

    def test_channel_and_slash_rank_answers_are_sent_as_embeds(self):
        bot = create_test_bot()

        class FakeChannel:
            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append((content, kwargs.get("embed")))

        class FakeResponse:
            async def defer(self, **kwargs):
                pass

        class FakeFollowup:
            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append((content, kwargs.get("embed")))

        channel = FakeChannel()
        followup = FakeFollowup()
        interaction = SimpleNamespace(
            response=FakeResponse(),
            followup=followup,
            user=SimpleNamespace(id=1),
            channel_id=123,
        )
        command = bot.tree.get_command("imperium")
        try:
            with patch(
                "src.discord_bot.answer_question",
                return_value="Resposta do ranking.",
            ):
                asyncio.run(bot._send_answer(channel, "Qual o win rate da Masha?"))
                asyncio.run(command.callback(interaction, "Quais buffs atuais?"))
                asyncio.run(bot._send_answer(channel, "Cotação do dólar"))
                asyncio.run(
                    command.callback(interaction, "Cotação do Bitcoin em USD")
                )

            for sent in (channel.sent, followup.sent):
                self.assertEqual(len(sent), 2)
                for content, embed in sent:
                    self.assertIsNone(content)
                    self.assertEqual(embed.title, "imperium z")
                    self.assertEqual(embed.footer.text, "imperiumz")
                    self.assertEqual(embed.color, discord.Color.red())
        finally:
            asyncio.run(bot.close())

    def test_joke_setup_and_punchline_are_sent_in_joke_embeds(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 321

            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append((content, kwargs.get("embed")))

        channel = FakeChannel()
        try:
            with patch(
                "src.discord_bot.answer_question",
                return_value="Não 🚫",
            ):
                asyncio.run(
                    bot._send_answer(
                        channel,
                        "Você sabe o que...",
                        (channel.id, 12),
                    )
                )
                asyncio.run(
                    bot._send_answer(
                        channel,
                        "Que?",
                        (channel.id, 12),
                    )
                )

            self.assertEqual(len(channel.sent), 2)
            for content, embed in channel.sent:
                self.assertIsNone(content)
                self.assertEqual(embed.title, "Piada do Imperium")
            self.assertIn("Não", channel.sent[0][1].description)
        finally:
            asyncio.run(bot.close())

    def test_joke_requests_and_open_setups_use_embeds_in_channel_chat(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 322

            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append((content, kwargs))

        channel = FakeChannel()

        def fake_message(author_id, content):
            return SimpleNamespace(
                author=SimpleNamespace(id=author_id, bot=False),
                channel=channel,
                guild=object(),
                content=content,
            )

        try:
            with patch("src.jokes.random.choice", return_value=JOKES[0]):
                asyncio.run(bot.on_message(fake_message(12, ".IA faz uma piada")))
                asyncio.run(
                    bot.on_message(fake_message(12, "Você sabe o que é...?"))
                )
                asyncio.run(
                    bot.on_message(fake_message(12, ".IA plmds faz uma piada"))
                )

            self.assertEqual(len(channel.sent), 3)
            for content, kwargs in channel.sent:
                self.assertIsNone(content)
                self.assertEqual(kwargs["embed"].title, "Piada do Imperium")
            self.assertIn("Por que o livro", channel.sent[0][1]["embed"].description)
            self.assertIn("Não 🚫", channel.sent[1][1]["embed"].description)
            self.assertIn("Por que o livro", channel.sent[2][1]["embed"].description)
        finally:
            asyncio.run(bot.close())

    def test_bot_can_recall_its_reply_after_a_short_greeting(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 323

            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append(content or kwargs.get("embed"))

        channel = FakeChannel()
        try:
            asyncio.run(bot._send_answer(channel, "Oi", (channel.id, 12)))
            first_reply = channel.sent[0]
            asyncio.run(
                bot._send_answer(
                    channel,
                    "O que você respondeu?",
                    (channel.id, 12),
                )
            )

            self.assertIn(first_reply, channel.sent[1])
        finally:
            asyncio.run(bot.close())

    def test_automated_promotion_waits_thirty_minutes_and_limits_role_ping(self):
        bot = create_test_bot()
        channel = MagicMock(spec=discord.TextChannel)
        channel.send = AsyncMock()
        bot.get_channel = MagicMock(return_value=channel)
        bot._read_partner_entries = AsyncMock(return_value=())
        try:
            with patch("src.discord_bot.asyncio.sleep", new=AsyncMock()) as sleep:
                asyncio.run(bot._send_next_promotion())

            sleep.assert_awaited_once_with(30 * 60)
            channel.send.assert_awaited_once()
            content = channel.send.await_args.args[0]
            allowed_mentions = channel.send.await_args.kwargs["allowed_mentions"]
            self.assertTrue(content.startswith(f"<@&{bot.promotion_role_id}>"))
            self.assertEqual(
                [role.id for role in allowed_mentions.roles],
                [bot.promotion_role_id],
            )
            self.assertEqual(bot.promotion_queue.get_state()[:2], (1, False))
        finally:
            asyncio.run(bot.close())

    def test_followup_context_is_temporary_and_isolated_per_user(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 123

            def __init__(self):
                self.sent = []

            async def send(self, content=None, **kwargs):
                self.sent.append(content or kwargs.get("embed"))

        channel = FakeChannel()
        try:
            with patch(
                "src.discord_bot.answer_question",
                return_value="Resposta.",
            ) as answer_question:
                asyncio.run(
                    bot._send_answer(
                        channel,
                        "Qual o meta atual do MLBB?",
                        (channel.id, 1),
                    )
                )
                asyncio.run(
                    bot._send_answer(channel, "Mais detalhes", (channel.id, 1))
                )
                asyncio.run(
                    bot._send_answer(channel, "Mais detalhes", (channel.id, 2))
                )
                bot.conversation_memory.remember(
                    channel.id,
                    3,
                    "Ranking do Masha",
                    now=datetime.now().astimezone() - timedelta(days=1),
                )
                asyncio.run(
                    bot._send_answer(channel, "Mais detalhes", (channel.id, 3))
                )

            calls = answer_question.call_args_list
            self.assertIsNone(calls[0].kwargs["previous_question"])
            self.assertEqual(
                calls[1].kwargs["previous_question"],
                "Qual o meta atual do MLBB?",
            )
            self.assertEqual(
                calls[1].kwargs["recent_questions"],
                ("Qual o meta atual do MLBB?",),
            )
            self.assertIsNone(calls[2].kwargs["previous_question"])
            self.assertIsNone(calls[3].kwargs["previous_question"])
        finally:
            asyncio.run(bot.close())

    def test_detects_ia_trigger_and_common_imperador_typos(self):
        for text in (
            ".IA",
            "IMPERADOR",
            "fala comigo, imperador, quando puder",
            "imperrador, me ajuda",
            "inmperador",
            "impreador",
            "impérador",
            "imperadores",
        ):
            with self.subTest(text=text):
                self.assertIsNotNone(find_wake_word_span(text))

        self.assertIsNone(find_wake_word_span("operador"))
        self.assertIsNone(find_wake_word_span("imperadorismo"))

    def test_activated_channel_is_shared_with_other_users(self):
        bot = create_test_bot()

        class FakeChannel:
            def __init__(self):
                self.id = id(self)
                self.sent = []

            async def send(self, content, **kwargs):
                self.sent.append(content)

        channel = FakeChannel()
        other_channel = FakeChannel()

        def fake_message(author_id, content, target_channel=channel):
            return SimpleNamespace(
                author=SimpleNamespace(id=author_id, bot=False),
                channel=target_channel,
                guild=object(),
                content=content,
            )

        try:
            with patch("src.discord_bot.answer_question", return_value="Resposta"):
                asyncio.run(bot.on_message(fake_message(1, ".IA oi")))
                asyncio.run(bot.on_message(fake_message(2, "E agora?")))
                asyncio.run(
                    bot.on_message(fake_message(3, "Outra pergunta", other_channel))
                )

            self.assertEqual(len(channel.sent), 2)
            self.assertEqual(channel.sent[0], "Resposta")
            self.assertNotIn(".IA parar", channel.sent[0])
            self.assertEqual(channel.sent[1], "Resposta")
            self.assertEqual(other_channel.sent, [])
            self.assertIn(channel.id, bot._active_channels)
        finally:
            asyncio.run(bot.close())

    def test_duplicate_discord_message_event_is_answered_only_once(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 46

            def __init__(self):
                self.sent = []

            async def send(self, content, **kwargs):
                self.sent.append(content)

        channel = FakeChannel()
        message = SimpleNamespace(
            id=987654321,
            author=SimpleNamespace(id=1, bot=False),
            channel=channel,
            guild=object(),
            content=".IA oi",
        )
        try:
            with patch("src.discord_bot.answer_question", return_value="Resposta"):
                asyncio.run(bot.on_message(message))
                asyncio.run(bot.on_message(message))
            self.assertEqual(channel.sent, ["Resposta"])
        finally:
            asyncio.run(bot.close())

    def test_shared_channel_session_expires_after_inactivity(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 44

            async def send(self, content, **kwargs):
                raise AssertionError("An inactive channel should not receive a reply.")

        channel = FakeChannel()
        bot._active_channels[channel.id] = 0
        message = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=False),
            channel=channel,
            guild=object(),
            content="Ainda está aí?",
        )
        try:
            asyncio.run(bot.on_message(message))
            self.assertNotIn(channel.id, bot._active_channels)
        finally:
            asyncio.run(bot.close())

    def test_stop_command_deactivates_the_channel(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 43

            def __init__(self):
                self.sent = []

            async def send(self, content, **kwargs):
                self.sent.append(content)

        channel = FakeChannel()
        bot._active_channels[channel.id] = 10**12
        message = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=False),
            channel=channel,
            guild=object(),
            content=".IA parar.",
        )
        try:
            asyncio.run(bot.on_message(message))
            self.assertNotIn(channel.id, bot._active_channels)
            self.assertIn("encerrada", channel.sent[0])
        finally:
            asyncio.run(bot.close())

    def test_ignores_bot_messages(self):
        bot = create_test_bot()

        class FakeChannel:
            id = 45

            async def send(self, content, **kwargs):
                raise AssertionError("Bot messages should not trigger a response.")

        channel = FakeChannel()
        message = SimpleNamespace(
            author=SimpleNamespace(id=1, bot=True),
            channel=channel,
            guild=object(),
            content=".IA",
        )
        try:
            asyncio.run(bot.on_message(message))
            self.assertNotIn(channel.id, bot._active_channels)
        finally:
            asyncio.run(bot.close())


if __name__ == "__main__":
    unittest.main()
