"""Memória local resumida, organizada em ciclos diários às 03:00."""

from datetime import datetime, timedelta
from dataclasses import dataclass, field
from pathlib import Path
import re
import sqlite3
import threading
import time

if __package__:
    from .retrieval import STOP_WORDS, normalize_text
else:
    from retrieval import STOP_WORDS, normalize_text

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MEMORY_PATH = ROOT / "data" / "conversation_memory.sqlite3"
MAX_SUMMARY_WORDS = 12
SENSITIVE_TERMS = {
    "abuso", "ansiedade", "api", "cartao", "chave", "codigo", "cpf",
    "depressao", "endereco", "email", "senha", "sexual", "suicidio",
    "telefone", "token", "violencia",
    "password", "passcode", "secret", "secrets", "address", "email",
    "phone", "credit", "card", "clave", "contrasena", "direccion",
    "telefono", "tarjeta", "secreto", "suicidio",
}
SUMMARY_STOP_WORDS = STOP_WORDS | {
    "about", "after", "again", "any", "are", "can", "could", "did",
    "does", "for", "from", "have", "help", "hello", "hey", "how", "into",
    "is", "it", "just", "me", "more", "please", "tell", "thanks", "that",
    "the", "this", "was", "what", "when", "where", "which", "who", "why",
    "with", "you", "your", "algo", "como", "con", "cual", "cuales",
    "cuenta", "dame", "dime", "gracias", "hola", "para", "por", "que",
    "quien", "quieres", "sabes", "sobre", "una",
    "agora", "ainda", "ajuda", "alguem", "assunto", "atual", "bem", "boa",
    "bom", "como", "consegue", "conta", "detalhe", "detalhes", "disso", "dessa",
    "desse", "dizer", "eae", "entao", "essa", "esse", "falar", "fala",
    "faz", "fazer", "hoje", "mais", "me", "mesmo", "menos", "melhor",
    "mim", "muito", "nada", "nao", "nesse", "nisso", "novo", "novamente",
    "ola", "oi", "opa", "outra", "outro", "para", "porque", "por", "favor",
    "pode",
    "posso", "qual", "quais", "quero", "queria", "retomar", "saber",
    "sobre", "tambem", "te", "tudo", "um", "uma", "voce", "voces",
}
SENSITIVE_INPUT_PATTERN = re.compile(
    r"(?:https?://|www\.|@|\b(?:\d[\s().-]*){8,}\b)",
    re.IGNORECASE,
)


def daily_cycle_key(now: datetime | None = None) -> str:
    current = now or datetime.now().astimezone()
    if current.tzinfo is None:
        current = current.astimezone()
    if current.hour < 3:
        current -= timedelta(days=1)
    return current.date().isoformat()


def next_daily_reset(now: datetime | None = None) -> datetime:
    current = now or datetime.now().astimezone()
    if current.tzinfo is None:
        current = current.astimezone()
    reset = current.replace(hour=3, minute=0, second=0, microsecond=0)
    if reset <= current:
        reset += timedelta(days=1)
    return reset


def contains_sensitive_content(question: str) -> bool:
    if SENSITIVE_INPUT_PATTERN.search(question):
        return True
    words = normalize_text(question).split()
    return bool(SENSITIVE_TERMS.intersection(words))


def summarize_question(question: str) -> str | None:
    if contains_sensitive_content(question):
        return None

    words = normalize_text(question).split()
    summary_words = []
    for word in words:
        if (
            len(word) < 3
            or word.isdigit()
            or word in SUMMARY_STOP_WORDS
            or word in summary_words
        ):
            continue
        summary_words.append(word)
        if len(summary_words) == MAX_SUMMARY_WORDS:
            break
    return " ".join(summary_words) or None


@dataclass(frozen=True)
class RecentConversationTurn:
    question: str
    normalized_question: str
    answer: str


@dataclass
class _RecentConversation:
    turns: list[RecentConversationTurn] = field(default_factory=list)
    expires_at: float = 0.0
    awaiting_joke_punchline: bool = False


class RecentConversationMemory:
    def __init__(
        self,
        ttl_seconds: int = 10 * 60,
        max_turns: int = 6,
    ) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_turns = max_turns
        self._conversations: dict[tuple[int, int], _RecentConversation] = {}
        self._lock = threading.Lock()

    def get_turns(
        self,
        conversation_key: tuple[int, int],
    ) -> tuple[RecentConversationTurn, ...]:
        now = time.monotonic()
        with self._lock:
            conversation = self._conversations.get(conversation_key)
            if conversation is None or conversation.expires_at <= now:
                self._conversations.pop(conversation_key, None)
                return ()
            return tuple(conversation.turns)

    def remember_turn(
        self,
        conversation_key: tuple[int, int],
        question: str,
        answer: str,
        normalized_question: str | None = None,
    ) -> None:
        question_for_privacy = normalized_question or question
        if contains_sensitive_content(question_for_privacy):
            return
        now = time.monotonic()
        with self._lock:
            conversation = self._conversations.get(conversation_key)
            if conversation is None or conversation.expires_at <= now:
                conversation = _RecentConversation()
                self._conversations[conversation_key] = conversation
            conversation.turns.append(
                RecentConversationTurn(
                    question=question,
                    normalized_question=question_for_privacy,
                    answer=answer,
                )
            )
            conversation.turns = conversation.turns[-self.max_turns:]
            conversation.expires_at = now + self.ttl_seconds

    def set_awaiting_joke_punchline(
        self,
        conversation_key: tuple[int, int],
    ) -> None:
        now = time.monotonic()
        with self._lock:
            conversation = self._conversations.get(conversation_key)
            if conversation is None or conversation.expires_at <= now:
                conversation = _RecentConversation()
                self._conversations[conversation_key] = conversation
            conversation.awaiting_joke_punchline = True
            conversation.expires_at = now + self.ttl_seconds

    def consume_awaiting_joke_punchline(
        self,
        conversation_key: tuple[int, int],
    ) -> bool:
        now = time.monotonic()
        with self._lock:
            conversation = self._conversations.get(conversation_key)
            if conversation is None or conversation.expires_at <= now:
                self._conversations.pop(conversation_key, None)
                return False
            if not conversation.awaiting_joke_punchline:
                return False
            conversation.awaiting_joke_punchline = False
            return True

    def is_awaiting_joke_punchline(
        self,
        conversation_key: tuple[int, int],
    ) -> bool:
        now = time.monotonic()
        with self._lock:
            conversation = self._conversations.get(conversation_key)
            if conversation is None or conversation.expires_at <= now:
                self._conversations.pop(conversation_key, None)
                return False
            return conversation.awaiting_joke_punchline

    def clear_channel(self, channel_id: int) -> None:
        with self._lock:
            for key in list(self._conversations):
                if key[0] == channel_id:
                    self._conversations.pop(key, None)


class ConversationMemory:
    def __init__(self, path: str | Path = DEFAULT_MEMORY_PATH) -> None:
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(
            self.path,
            check_same_thread=False,
            timeout=5,
        )
        self._connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversation_contexts (
                channel_id TEXT NOT NULL,
                user_id TEXT NOT NULL,
                cycle_key TEXT NOT NULL,
                summary TEXT NOT NULL,
                PRIMARY KEY (channel_id, user_id)
            )
            """
        )
        self._connection.commit()
        self._closed = False

    def get(
        self,
        channel_id: int,
        user_id: int,
        now: datetime | None = None,
    ) -> str | None:
        cycle_key = daily_cycle_key(now)
        with self._lock:
            self._purge_before(cycle_key)
            row = self._connection.execute(
                """
                SELECT summary
                FROM conversation_contexts
                WHERE channel_id = ? AND user_id = ? AND cycle_key = ?
                """,
                (str(channel_id), str(user_id), cycle_key),
            ).fetchone()
            self._connection.commit()
        return row[0] if row else None

    def remember(
        self,
        channel_id: int,
        user_id: int,
        question: str,
        now: datetime | None = None,
    ) -> None:
        summary = summarize_question(question)
        if summary is None:
            return

        cycle_key = daily_cycle_key(now)
        with self._lock:
            self._purge_before(cycle_key)
            row = self._connection.execute(
                """
                SELECT summary
                FROM conversation_contexts
                WHERE channel_id = ? AND user_id = ? AND cycle_key = ?
                """,
                (str(channel_id), str(user_id), cycle_key),
            ).fetchone()
            existing_words = row[0].split() if row else []
            summary_words = existing_words + [
                word for word in summary.split() if word not in existing_words
            ]
            summary = " ".join(summary_words[-MAX_SUMMARY_WORDS:])
            self._connection.execute(
                """
                INSERT INTO conversation_contexts
                    (channel_id, user_id, cycle_key, summary)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(channel_id, user_id) DO UPDATE SET
                    cycle_key = excluded.cycle_key,
                    summary = excluded.summary
                """,
                (str(channel_id), str(user_id), cycle_key, summary),
            )
            self._connection.commit()

    def clear_before_current_cycle(
        self,
        now: datetime | None = None,
    ) -> int:
        cycle_key = daily_cycle_key(now)
        with self._lock:
            deleted = self._purge_before(cycle_key)
            self._connection.commit()
        return deleted

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True

    def _purge_before(self, cycle_key: str) -> int:
        cursor = self._connection.execute(
            "DELETE FROM conversation_contexts WHERE cycle_key < ?",
            (cycle_key,),
        )
        return cursor.rowcount
