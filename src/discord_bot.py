"""Bot do Discord com comando slash e gatilhos de conversa compartilhada."""

import asyncio
import logging
import os
from collections import OrderedDict
from pathlib import Path
import re
import sqlite3
import time
from datetime import datetime

import discord
from discord import app_commands
from discord.ext import commands

from .chat import answer_question
from .conversation_memory import (
    DEFAULT_MEMORY_PATH,
    ConversationMemory,
    RecentConversationMemory,
    next_daily_reset,
)
from .crypto_online import CryptoClient, currency_query_for_question
from .hero_wiki import (
    HeroWikiClient,
    is_hero_combo_question,
    is_hero_identification_question,
    is_hero_quality_question,
)
from .news_online import TerraNewsClient
from .patch_notes_online import PatchNotesClient
from .promotion import (
    DEFAULT_STATE_PATH as DEFAULT_PROMOTION_STATE_PATH,
    IMPERIUM_SITE_URL,
    PROMOTION_INTERVAL_SECONDS,
    PartnerEntry,
    PromotionQueueState,
    get_promotion_message,
    parse_partner_entry,
)
from .rank_online import OfficialRankClient, rank_metric_for_question
from .retrieval import (
    DialogueRetriever,
    is_single_typo,
    load_dialogues,
    normalize_text,
)
from .social_online import SocialClient
from .jokes import (
    answer_joke_request,
    is_joke_request,
    is_joke_setup,
    joke_laughter_response,
)
from .translation import (
    LANGUAGE_ERROR_MESSAGES,
    TranslationClient,
    TranslationError,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "conversas_mlbb.txt"
MAX_QUESTION_LENGTH = 1000
DISCORD_MESSAGE_LIMIT = 2000
ACTIVE_SESSION_SECONDS = 10 * 60
MAX_PROCESSED_MESSAGE_IDS = 1024
DEFAULT_PROMOTION_TARGET_CHANNEL_ID = 1524159392138924222
DEFAULT_PARTNER_SOURCE_CHANNEL_ID = 1582481486928683223
DEFAULT_PROMOTION_ROLE_ID = 1524134884724178974
WAKE_WORD = "imperador"
WAKE_WORD_PATTERN = re.compile(r"[^\W\d_]+", re.UNICODE)
IA_TRIGGER_PATTERN = re.compile(r"(?<!\w)\.ia(?!\w)", re.IGNORECASE)
logger = logging.getLogger(__name__)


def find_wake_word_span(text: str) -> tuple[int, int] | None:
    shortcut = IA_TRIGGER_PATTERN.search(text)
    if shortcut is not None:
        return shortcut.span()

    for match in WAKE_WORD_PATTERN.finditer(text):
        word = normalize_text(match.group())
        if word == "imperadores" or is_single_typo(word, WAKE_WORD):
            return match.span()
    return None


def split_discord_message(text: str) -> list[str]:
    chunks = []
    while len(text) > DISCORD_MESSAGE_LIMIT:
        split_at = text.rfind("\n", 0, DISCORD_MESSAGE_LIMIT)
        if split_at < DISCORD_MESSAGE_LIMIT // 2:
            split_at = text.rfind(" ", 0, DISCORD_MESSAGE_LIMIT)
        if split_at < DISCORD_MESSAGE_LIMIT // 2:
            split_at = DISCORD_MESSAGE_LIMIT
        else:
            split_at += 1
        chunks.append(text[:split_at])
        text = text[split_at:]
    if text:
        chunks.append(text)
    return chunks


def is_online_mlbb_question(question: str) -> bool:
    return (
        rank_metric_for_question(question) is not None
        or is_hero_quality_question(question)
        or is_hero_combo_question(question)
        or is_hero_identification_question(question)
    )


def is_online_currency_question(question: str) -> bool:
    return currency_query_for_question(question) is not None


def create_mlbb_embed(description: str) -> discord.Embed:
    embed = discord.Embed(
        title="imperium z",
        description=description,
        color=discord.Color.red(),
    )
    embed.set_footer(text="imperiumz")
    return embed


def create_joke_embed(description: str) -> discord.Embed:
    embed = discord.Embed(
        title="Piada do Imperium",
        description=description,
        color=discord.Color.red(),
    )
    embed.set_footer(text="imperiumz")
    return embed


def _configured_discord_id(name: str, default: int) -> int:
    value = os.environ.get(name, str(default)).strip()
    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} precisa ser um ID numérico do Discord.") from exc


class ImperiumBot(commands.Bot):
    def __init__(
        self,
        memory_path: str | Path = DEFAULT_MEMORY_PATH,
        promotion_state_path: str | Path = DEFAULT_PROMOTION_STATE_PATH,
    ) -> None:
        intents = discord.Intents.none()
        intents.guilds = True
        intents.guild_messages = True
        intents.message_content = True
        super().__init__(command_prefix=commands.when_mentioned, intents=intents)
        self.retriever = DialogueRetriever(load_dialogues(DATA_PATH))
        self.rank_client = OfficialRankClient()
        self.crypto_client = CryptoClient()
        self.social_client = SocialClient()
        self.patch_notes_client = PatchNotesClient()
        self.news_client = TerraNewsClient()
        self.hero_wiki_client = HeroWikiClient()
        self.conversation_memory = ConversationMemory(memory_path)
        self.recent_conversation_memory = RecentConversationMemory(
            ttl_seconds=ACTIVE_SESSION_SECONDS
        )
        self.translation_client = TranslationClient()
        self.promotion_queue = PromotionQueueState(promotion_state_path)
        self.promotion_target_channel_id = _configured_discord_id(
            "IMPERIUM_PROMOTION_CHANNEL_ID",
            DEFAULT_PROMOTION_TARGET_CHANNEL_ID,
        )
        self.partner_source_channel_id = _configured_discord_id(
            "IMPERIUM_PARTNER_CHANNEL_ID",
            DEFAULT_PARTNER_SOURCE_CHANNEL_ID,
        )
        self.promotion_role_id = _configured_discord_id(
            "IMPERIUM_PROMOTION_ROLE_ID",
            DEFAULT_PROMOTION_ROLE_ID,
        )
        self._active_channels: dict[int, float] = {}
        self._processed_message_ids: OrderedDict[int, None] = OrderedDict()
        self._memory_reset_task: asyncio.Task | None = None
        self._promotion_task: asyncio.Task | None = None

    async def setup_hook(self) -> None:
        guild_id = os.environ.get("DISCORD_GUILD_ID", "").strip()
        if guild_id:
            try:
                guild = discord.Object(id=int(guild_id))
            except ValueError as exc:
                raise RuntimeError(
                    "DISCORD_GUILD_ID precisa ser um ID numérico de servidor."
                ) from exc
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info("Comando slash sincronizado no servidor de teste.")
        else:
            await self.tree.sync()
            logger.info("Comandos slash globais sincronizados.")
        self._start_background_tasks()

    def _start_background_tasks(self) -> None:
        if self._memory_reset_task is None or self._memory_reset_task.done():
            self._memory_reset_task = asyncio.create_task(
                self._run_daily_memory_reset()
            )
        if self._promotion_task is None or self._promotion_task.done():
            self._promotion_task = asyncio.create_task(
                self._run_automated_promotions()
            )

    async def on_ready(self) -> None:
        logger.info("Imperium AI conectada como %s.", self.user)
        self._start_background_tasks()

    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return

        message_id = getattr(message, "id", None)
        if message_id is not None:
            if message_id in self._processed_message_ids:
                return
            self._processed_message_ids[message_id] = None
            if len(self._processed_message_ids) > MAX_PROCESSED_MESSAGE_IDS:
                self._processed_message_ids.popitem(last=False)

        channel_id = message.channel.id
        content = message.content.strip()
        if not content:
            return

        if normalize_text(content) in {"ia parar", "parar ia"}:
            was_active = self._active_channels.pop(channel_id, None) is not None
            self.recent_conversation_memory.clear_channel(channel_id)
            status = (
                "Conversa compartilhada encerrada neste canal."
                if was_active
                else "Não há conversa ativa neste canal."
            )
            await message.channel.send(
                status,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            return

        now = time.monotonic()
        expired_channels = [
            active_channel
            for active_channel, expires_at in self._active_channels.items()
            if expires_at <= now
        ]
        for active_channel in expired_channels:
            self._active_channels.pop(active_channel, None)

        trigger_span = find_wake_word_span(content)
        if trigger_span is not None:
            self._active_channels[channel_id] = now + ACTIVE_SESSION_SECONDS
            start, end = trigger_span
            question = (content[:start] + " " + content[end:]).strip(
                " \t\r\n.,;:!?"
            )
            if question:
                await self._send_answer(
                    message.channel,
                    question,
                    (channel_id, message.author.id),
                )
            else:
                await message.channel.send(
                    "Oi! Estou aqui. O que vamos conversar?",
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            return

        expires_at = self._active_channels.get(channel_id)
        if expires_at is None or expires_at <= now:
            self._active_channels.pop(channel_id, None)
            return

        self._active_channels[channel_id] = now + ACTIVE_SESSION_SECONDS
        await self._send_answer(
            message.channel,
            content,
            (channel_id, message.author.id),
        )

    async def _prepare_question(self, question: str) -> tuple[str, str]:
        try:
            return await asyncio.to_thread(
                self.translation_client.to_portuguese,
                question,
            )
        except TranslationError as exc:
            logger.warning("Falha na tradução da pergunta: %s", exc)
            language = self.translation_client.detect_language(question)
            return f"__TRANSLATION_ERROR__:{language}", language

    async def _answer_prepared_question(
        self,
        question: str,
        conversation_key: tuple[int, int] | None,
        normalized_question: str,
        language: str,
    ) -> str:
        previous_question = None
        previous_answer = None
        recent_turns = ()
        if conversation_key is not None:
            recent_turns = self.recent_conversation_memory.get_turns(
                conversation_key
            )
            if recent_turns:
                previous_question = recent_turns[-1].normalized_question
                previous_answer = recent_turns[-1].answer
            else:
                previous_question = await asyncio.to_thread(
                    self.conversation_memory.get,
                    conversation_key[0],
                    conversation_key[1],
                )

        if normalized_question.startswith("__TRANSLATION_ERROR__:"):
            return LANGUAGE_ERROR_MESSAGES[language]

        pending_joke = False
        if conversation_key is not None:
            pending_joke = self.recent_conversation_memory.is_awaiting_joke_punchline(
                conversation_key
            )
            if pending_joke and not (
                is_joke_setup(normalized_question)
                or is_joke_request(normalized_question)
            ):
                self.recent_conversation_memory.consume_awaiting_joke_punchline(
                    conversation_key
                )

        if pending_joke and not (
            is_joke_setup(normalized_question)
            or is_joke_request(normalized_question)
        ):
            answer = joke_laughter_response()
        else:
            answer = await asyncio.to_thread(
                answer_question,
                normalized_question,
                self.retriever,
                self.rank_client,
                self.crypto_client,
                self.social_client,
                self.patch_notes_client,
                self.news_client,
                self.hero_wiki_client,
                previous_question=previous_question,
                previous_answer=previous_answer,
                recent_questions=tuple(
                    turn.normalized_question for turn in recent_turns
                ),
            )

        if is_joke_setup(normalized_question) and conversation_key is not None:
            self.recent_conversation_memory.set_awaiting_joke_punchline(
                conversation_key
            )

        try:
            localized_answer = await asyncio.to_thread(
                self.translation_client.from_portuguese,
                answer,
                language,
            )
        except TranslationError as exc:
            logger.warning("Falha na tradução da resposta: %s", exc)
            return LANGUAGE_ERROR_MESSAGES[language]

        if conversation_key is not None:
            await asyncio.to_thread(
                self.conversation_memory.remember,
                conversation_key[0],
                conversation_key[1],
                normalized_question,
            )
            self.recent_conversation_memory.remember_turn(
                conversation_key,
                question,
                answer,
                normalized_question=normalized_question,
            )
        return localized_answer

    async def _answer_with_context(
        self,
        question: str,
        conversation_key: tuple[int, int] | None,
    ) -> str:
        normalized_question, language = await self._prepare_question(question)
        return await self._answer_prepared_question(
            question,
            conversation_key,
            normalized_question,
            language,
        )

    async def _run_daily_memory_reset(self) -> None:
        while True:
            now = datetime.now().astimezone()
            reset_at = next_daily_reset(now)
            await asyncio.sleep((reset_at - now).total_seconds())
            deleted = await asyncio.to_thread(
                self.conversation_memory.clear_before_current_cycle
            )
            logger.info(
                "Novo ciclo diário iniciado; %d resumos de conversa apagados.",
                deleted,
            )

    async def _read_partner_entries(self) -> tuple[PartnerEntry, ...]:
        try:
            channel = self.get_channel(self.partner_source_channel_id)
            if channel is None:
                channel = await self.fetch_channel(self.partner_source_channel_id)
            if not isinstance(channel, discord.TextChannel):
                raise RuntimeError(
                    "O canal de parceiros configurado não é um canal de texto."
                )
            entries = []
            seen_urls = set()
            async for message in channel.history(limit=200):
                if message.author.bot:
                    continue
                entry = parse_partner_entry(message.content)
                if entry is None or entry.url in seen_urls:
                    continue
                entries.append(entry)
                seen_urls.add(entry.url)
            return tuple(entries)
        except (discord.DiscordException, RuntimeError) as exc:
            logger.error("Não foi possível ler o canal de parceiros: %s", exc)
            return ()

    async def _run_automated_promotions(self) -> None:
        while True:
            try:
                await self._send_next_promotion()
            except asyncio.CancelledError:
                raise
            except (discord.DiscordException, RuntimeError, sqlite3.Error):
                logger.exception(
                    "Falha ao enviar mensagem automática; "
                    "a fila tentará novamente após o próximo intervalo."
                )
                await asyncio.sleep(PROMOTION_INTERVAL_SECONDS)

    async def _send_next_promotion(self) -> None:
        _, _, last_sent_at = await asyncio.to_thread(
            self.promotion_queue.get_state
        )
        now = time.time()
        delay = PROMOTION_INTERVAL_SECONDS
        if last_sent_at is not None:
            delay = max(
                0.0,
                last_sent_at + PROMOTION_INTERVAL_SECONDS - now,
            )
        await asyncio.sleep(delay)

        index, ping_next, _ = await asyncio.to_thread(
            self.promotion_queue.get_state
        )
        channel = self.get_channel(self.promotion_target_channel_id)
        if channel is None:
            channel = await self.fetch_channel(
                self.promotion_target_channel_id
            )
        if not isinstance(channel, discord.TextChannel):
            raise RuntimeError(
                "O canal promocional configurado não é um canal de texto."
            )

        partners = await self._read_partner_entries()
        content = get_promotion_message(index, partners)
        if ping_next:
            content = f"<@&{self.promotion_role_id}> {content}"
            allowed_mentions = discord.AllowedMentions(
                roles=[discord.Object(id=self.promotion_role_id)]
            )
        else:
            allowed_mentions = discord.AllowedMentions.none()
        await channel.send(
            content,
            allowed_mentions=allowed_mentions,
        )
        await asyncio.to_thread(self.promotion_queue.record_sent)
        logger.info(
            "Publicação promocional %d/1000 enviada%s.",
            index + 1,
            " com menção ao cargo" if ping_next else "",
        )

    async def close(self) -> None:
        for task in (self._memory_reset_task, self._promotion_task):
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        await asyncio.to_thread(self.conversation_memory.close)
        await asyncio.to_thread(self.promotion_queue.close)
        await super().close()

    async def _send_answer(
        self,
        channel: discord.abc.Messageable,
        question: str,
        conversation_key: tuple[int, int] | None = None,
    ) -> None:
        normalized_question, language = await self._prepare_question(question)
        pending_joke = (
            conversation_key is not None
            and self.recent_conversation_memory.is_awaiting_joke_punchline(
                conversation_key
            )
        )
        joke_embed = (
            is_joke_request(normalized_question)
            or is_joke_setup(normalized_question)
            or pending_joke
        )
        answer = await self._answer_prepared_question(
            question,
            conversation_key,
            normalized_question,
            language,
        )

        use_embed = (
            joke_embed
            or is_online_mlbb_question(normalized_question)
            or is_online_currency_question(normalized_question)
        )
        for chunk in split_discord_message(answer):
            if use_embed:
                await channel.send(
                    embed=(
                        create_joke_embed(chunk)
                        if joke_embed
                        else create_mlbb_embed(chunk)
                    ),
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            else:
                await channel.send(
                    chunk,
                    allowed_mentions=discord.AllowedMentions.none(),
                )


def create_bot(
    memory_path: str | Path = DEFAULT_MEMORY_PATH,
    promotion_state_path: str | Path = DEFAULT_PROMOTION_STATE_PATH,
) -> ImperiumBot:
    bot = ImperiumBot(memory_path, promotion_state_path)

    @bot.tree.command(
        name="imperium",
        description="Faça uma pergunta para o Imperium AI.",
    )
    @app_commands.describe(pergunta="Pergunta sobre MLBB, comunidade ou outros assuntos.")
    @app_commands.checks.cooldown(
        1,
        5.0,
        key=lambda interaction: interaction.user.id,
    )
    async def imperium(
        interaction: discord.Interaction,
        pergunta: str,
    ) -> None:
        question = pergunta.strip()
        if not question:
            await interaction.response.send_message(
                "Escreva uma pergunta para eu poder ajudar.",
                ephemeral=True,
            )
            return
        if len(question) > MAX_QUESTION_LENGTH:
            await interaction.response.send_message(
                f"A pergunta deve ter no máximo {MAX_QUESTION_LENGTH} caracteres.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(thinking=True)
        conversation_key = (
            (interaction.channel_id, interaction.user.id)
            if interaction.channel_id is not None
            else None
        )
        normalized_question, language = await bot._prepare_question(question)
        pending_joke = (
            conversation_key is not None
            and bot.recent_conversation_memory.is_awaiting_joke_punchline(
                conversation_key
            )
        )
        joke_embed = (
            is_joke_request(normalized_question)
            or is_joke_setup(normalized_question)
            or pending_joke
        )
        answer = await bot._answer_prepared_question(
            question,
            conversation_key,
            normalized_question,
            language,
        )
        use_embed = (
            joke_embed
            or is_online_mlbb_question(normalized_question)
            or is_online_currency_question(normalized_question)
        )
        for chunk in split_discord_message(answer):
            if use_embed:
                await interaction.followup.send(
                    embed=(
                        create_joke_embed(chunk)
                        if joke_embed
                        else create_mlbb_embed(chunk)
                    ),
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            else:
                await interaction.followup.send(
                    chunk,
                    allowed_mentions=discord.AllowedMentions.none(),
                )

    @bot.tree.error
    async def on_app_command_error(
        interaction: discord.Interaction,
        error: app_commands.AppCommandError,
    ) -> None:
        if isinstance(error, app_commands.CommandOnCooldown):
            message = (
                f"Espere {error.retry_after:.1f} segundos antes de perguntar de novo."
            )
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
            return

        logger.error(
            "Falha ao executar comando slash.",
            exc_info=(type(error), error, error.__traceback__),
        )
        message = "Não consegui responder agora. Tente novamente em alguns instantes."
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)

    return bot


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    token = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError(
            "Defina a variável de ambiente DISCORD_BOT_TOKEN antes de iniciar o bot."
        )
    if any(ord(character) < 32 or ord(character) == 127 for character in token):
        raise RuntimeError(
            "DISCORD_BOT_TOKEN contém caracteres de controle. "
            "Copie novamente o token do bot sem quebras de linha."
        )
    create_bot().run(token)


if __name__ == "__main__":
    main()
