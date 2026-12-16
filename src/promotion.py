"""Mensagens programadas e lista de parceiros fornecida pelo servidor."""

from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
import threading
import time
from urllib.parse import urlparse

from .rank_online import RANK_PAGE_URL
from .retrieval import normalize_text

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_STATE_PATH = ROOT / "data" / "promotion_state.sqlite3"
PROMOTION_INTERVAL_SECONDS = 30 * 60
PROMOTION_MESSAGE_COUNT = 1000
IMPERIUM_SITE_URL = "https://imperiumz.onrender.com/"
HERO_PROMOTION_TERMS = {"heroi", "herois", "personagem", "personagens"}
MENTION_PATTERN = re.compile(r"@(?:everyone|here|[!&]?\d+)", re.IGNORECASE)

PROMOTION_OPENERS = (
    "Bora",
    "Que tal",
    "Quem anima",
    "Partiu",
    "Convite aberto pra",
    "Hoje combina com",
    "Topa",
    "Vamos combinar de",
    "Uma ideia pra hoje:",
    "Se bater vontade, bora",
    "A comunidade convida pra",
    "Tem espaço pra quem quer",
    "Chama a galera pra",
    "Uma boa pedida é",
    "Que tal reunir o pessoal pra",
    "Já pensou em",
    "Se estiver a fim, vem",
    "Pra variar um pouco, que tal",
    "O próximo plano pode ser",
    "A dica da vez é",
    "Quem estiver livre pode",
    "Chega junto pra",
    "Um plano simples:",
    "Pra curtir em grupo, vale",
    "A próxima aventura pode ser",
)

PROMOTION_TOPICS = (
    "jogar uma partida casual de MLBB",
    "testar um herói diferente",
    "montar uma equipe com amigos",
    "conhecer melhor a comunidade",
    "compartilhar uma dica de jogo",
    "conferir as novidades do MLBB",
    "trocar ideia sobre o meta",
    "aprender uma função nova",
    "convidar alguém pra jogar",
    "descobrir criadores de conteúdo",
    "organizar uma partida entre amigos",
    "fazer uma pausa com um jogo leve",
    "conhecer outros fãs de MLBB",
    "conversar sobre estratégias",
    "experimentar uma composição diferente",
    "compartilhar um momento engraçado da partida",
    "dar boas-vindas a novos jogadores",
    "falar sobre seu herói favorito",
    "descobrir um canal parceiro",
    "reunir o time para uma partida",
    "trocar recomendações de conteúdo",
    "aprender com uma partida recente",
    "jogar sem pressão e se divertir",
    "conhecer as atividades da comunidade",
    "conversar sobre atualizações do jogo",
    "montar um grupo para jogar",
    "compartilhar uma jogada marcante",
    "experimentar uma rota diferente",
    "fazer novas amizades na comunidade",
    "encontrar companhia para jogar",
    "discutir dicas sem clima de cobrança",
    "conhecer outros servidores de MLBB",
    "participar de um papo descontraído",
    "ajudar alguém que está começando",
    "celebrar uma boa partida em equipe",
    "descobrir conteúdos feitos pela comunidade",
    "escolher um objetivo de treino",
    "chamar os amigos para uma partida",
    "falar sobre novidades com respeito",
    "aproveitar o jogo no seu próprio ritmo",
)


@dataclass(frozen=True)
class PartnerEntry:
    name: str
    kind: str
    url: str
    description: str


def build_promotion_messages(
    site_url: str = IMPERIUM_SITE_URL,
    rank_url: str = RANK_PAGE_URL,
) -> tuple[str, ...]:
    messages = tuple(
        (
            f"{opener} {topic}! Confira o ranking oficial dos heróis do MLBB: "
            f"{rank_url}"
            if HERO_PROMOTION_TERMS.intersection(normalize_text(topic).split())
            else f"{opener} {topic}! Conheça a IMPERIUMz: {site_url}"
        )
        for opener in PROMOTION_OPENERS
        for topic in PROMOTION_TOPICS
    )
    if len(messages) != PROMOTION_MESSAGE_COUNT or len(set(messages)) != len(messages):
        raise ValueError(
            "A biblioteca promocional precisa conter 1.000 mensagens únicas."
        )
    return messages


PROMOTION_MESSAGES = build_promotion_messages()


def parse_partner_entry(content: str) -> PartnerEntry | None:
    parts = [part.strip() for part in content.split("|")]
    if len(parts) != 4:
        return None

    name, kind, url, description = parts
    normalized_kind = kind.casefold()
    if not name or len(name) > 80:
        return None
    if normalized_kind not in {"influencer", "servidor"}:
        return None
    parsed_url = urlparse(url)
    if parsed_url.scheme != "https" or not parsed_url.netloc:
        return None
    if any(ord(char) < 32 for char in content) or MENTION_PATTERN.search(content):
        return None
    if len(description) > 180:
        return None

    return PartnerEntry(
        name=name,
        kind=normalized_kind,
        url=url,
        description=description,
    )


def get_promotion_message(
    index: int,
    partners: tuple[PartnerEntry, ...] = (),
) -> str:
    message = PROMOTION_MESSAGES[index % PROMOTION_MESSAGE_COUNT]
    if index % 2 == 1 and partners:
        partner = partners[(index // 2) % len(partners)]
        description = f" — {partner.description}" if partner.description else ""
        return (
            f"{message} Parceiro {partner.kind}: {partner.name}{description} "
            f"{partner.url}"
        )
    return message


class PromotionQueueState:
    def __init__(self, path: str | Path = DEFAULT_STATE_PATH) -> None:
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
            CREATE TABLE IF NOT EXISTS promotion_queue (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                next_index INTEGER NOT NULL,
                ping_next INTEGER NOT NULL,
                last_sent_at REAL
            )
            """
        )
        self._connection.execute(
            """
            INSERT OR IGNORE INTO promotion_queue
                (id, next_index, ping_next, last_sent_at)
            VALUES (1, 0, 1, NULL)
            """
        )
        self._connection.commit()
        self._closed = False

    def get_state(self) -> tuple[int, bool, float | None]:
        with self._lock:
            row = self._connection.execute(
                """
                SELECT next_index, ping_next, last_sent_at
                FROM promotion_queue WHERE id = 1
                """
            ).fetchone()
        if row is None:
            raise RuntimeError("Não foi possível ler o estado da fila promocional.")
        return row[0], bool(row[1]), row[2]

    def record_sent(self, sent_at: float | None = None) -> None:
        current_index, ping_next, _ = self.get_state()
        with self._lock:
            cursor = self._connection.execute(
                """
                UPDATE promotion_queue
                SET next_index = ?, ping_next = ?, last_sent_at = ?
                WHERE id = 1
                """,
                (
                    (current_index + 1) % PROMOTION_MESSAGE_COUNT,
                    0 if ping_next else 1,
                    sent_at if sent_at is not None else time.time(),
                ),
            )
            if cursor.rowcount != 1:
                raise RuntimeError("Não foi possível avançar a fila promocional.")
            self._connection.commit()

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                self._connection.close()
                self._closed = True
