"""Consulta estatísticas atuais da página oficial de ranking do MLBB."""

from dataclasses import dataclass
from datetime import datetime
import json
import math
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

if __package__:
    from .retrieval import is_single_typo, normalize_text
else:
    from retrieval import is_single_typo, normalize_text

RANK_PAGE_URL = "https://www.mobilelegends.com/rank"
RANK_API_URL = "https://api.gms.moontontech.com/api/gms/source/2669606/2756567"
REQUEST_TIMEOUT_SECONDS = 15
CACHE_SECONDS = 300
PAGE_SIZE = 200
MAX_PAGES = 5

FIELDS = [
    "_updatedAt",
    "main_hero",
    "main_hero_appearance_rate",
    "main_hero_ban_rate",
    "main_hero_win_rate",
    "main_heroid",
    "data.sub_hero.heroid",
    "data.sub_hero.increase_win_rate",
]
HERO_CONTEXT_WORDS = {
    "heroi", "herois", "personagem", "personagens", "hero", "heroes",
    "character", "characters", "mlbb", "mobile",
}
PATCH_CHANGE_WORDS = {
    "buff", "nerf", "patch", "balance", "mudanca", "mudancas",
    "alteracao", "alteracoes", "update", "updates",
}
HERO_LIST_WORDS = {"todos", "todas", "lista", "listar", "list", "all"}
HERO_STATS_WORDS = {
    "stat", "stats", "estatistica", "estatisticas", "dado", "dados",
    "informacao", "informacoes", "taxa", "taxas",
}
RANK_QUESTION_STOP_WORDS = {
    "a", "as", "ao", "com", "da", "das", "de", "do", "dos", "e",
    "em", "for", "has", "heroi", "herois", "hero", "heroes", "how",
    "is", "are", "maior", "mais", "melhor", "melhores", "meta", "mobile",
    "most", "highest", "best", "na", "nas", "no", "nos", "o", "of", "on",
    "os", "pick", "qual", "quais", "quem", "ban", "bom", "bons", "boa",
    "boas", "forte", "fortes", "fraco", "fracos", "fraca", "fracas",
    "good", "strong",
    "ranking", "rate", "rates", "stat", "stats", "taxa", "taxas", "tem",
    "the", "top", "win", "winrate", "with", "what", "which", "who",
    "atual", "atualizada", "atualizado", "banida", "banido", "banimento",
    "banimentos", "counter", "counters", "contra", "para",
    "dado", "dados", "estatistica", "estatisticas", "information",
    "informacao", "informacoes", "personagem", "personagens", "character",
    "characters", "mlbb", "vitoria", "nao", "sao", "solo", "queue",
}


class RankLookupError(RuntimeError):
    """Falha explícita ao consultar ou interpretar o ranking oficial."""


@dataclass(frozen=True)
class RankedHero:
    hero_id: int
    name: str
    pick_rate: float
    win_rate: float
    ban_rate: float
    updated_at: int
    counter_ids: tuple[int, ...]


def _matches_any_word(words: set[str], expected_words: set[str]) -> bool:
    return any(
        word.startswith(expected)
        or (
            len(expected) >= 4
            and len(word) >= 4
            and is_single_typo(word, expected)
        )
        for word in words
        for expected in expected_words
    )


def rank_metric_for_question(question: str) -> str | None:
    normalized = normalize_text(question)
    words = set(normalized.split())
    if "meu rank" in normalized or "meu elo" in normalized:
        return None

    if _matches_any_word(words, PATCH_CHANGE_WORDS):
        return "patch_changes"
    if (
        HERO_LIST_WORDS.intersection(words)
        and _matches_any_word(words, HERO_CONTEXT_WORDS)
    ):
        return "hero_list"
    if _matches_any_word(words, {"counter"}) or "contra" in words:
        return "counter"
    if _matches_any_word(words, {"ban"}) or "ban rate" in normalized:
        return "ban_rate"
    if _matches_any_word(words, {"pick"}) or "taxa de escolha" in normalized:
        return "pick_rate"
    if _matches_any_word(words, {"winrate"}) or "win rate" in normalized:
        return "win_rate"
    if "taxa de vitoria" in normalized and words.intersection(
        {"heroi", "herois", "rank", "ranking", "mlbb", "top", "meta"}
    ):
        return "win_rate"
    if _matches_any_word(words, HERO_STATS_WORDS):
        return "hero_stats"

    current_strength_query = _matches_any_word(
        words, {"meta", "forte", "tier", "ranking", "rank", "top"}
    )
    hero_context = _matches_any_word(words, HERO_CONTEXT_WORDS)
    if "melhor" in words and hero_context:
        return "win_rate"
    if current_strength_query and (
        hero_context
        or _matches_any_word(words, {"ranking", "rank", "forte"})
        or _matches_any_word(words, {"meta"})
    ):
        return "win_rate"
    return None


def question_has_hero_name_candidate(question: str) -> bool:
    words = set(normalize_text(question).split())
    return bool(words - RANK_QUESTION_STOP_WORDS)


class OfficialRankClient:
    def __init__(self) -> None:
        self._cached_entries: list[RankedHero] | None = None
        self._cache_expires_at = 0.0

    def answer(self, question: str, metric: str) -> str:
        entries = self._get_entries()
        requested_hero = self._find_hero(question, entries)
        updated_text = self._format_update_time(entries)
        update_note = f"Atualizado em {updated_text}."

        if metric == "hero_list":
            hero_names = sorted(
                {entry.name for entry in entries},
                key=normalize_text,
            )
            return (
                f"Heróis presentes nos dados atuais do ranking "
                f"({len(hero_names)}): {', '.join(hero_names)}. {update_note}"
            )

        if metric == "hero_stats" and requested_hero is None:
            return (
                "Não identifiquei o nome de um herói nos dados atuais. "
                "Confira a grafia ou peça a lista de heróis do ranking. "
                f"{update_note}"
            )

        if metric == "counter":
            if requested_hero is None:
                return (
                    "Diga o nome do herói para consultar a coluna Counter Hero "
                    f"do ranking oficial. {update_note}"
                )
            names_by_id = {entry.hero_id: entry.name for entry in entries}
            target = next(
                entry for entry in entries if entry.hero_id == requested_hero.hero_id
            )
            counters = [
                names_by_id[counter_id]
                for counter_id in target.counter_ids
                if counter_id in names_by_id
            ]
            if not counters:
                return (
                    f"Não encontrei counters listados para {target.name} nos dados "
                    f"recebidos. {update_note}"
                )
            return (
                f"O site lista estes counters para {target.name}: "
                f"{', '.join(counters[:5])}. {update_note}"
            )

        metric_names = {
            "win_rate": ("win rate", "win_rate"),
            "pick_rate": ("pick rate", "pick_rate"),
            "ban_rate": ("ban rate", "ban_rate"),
            "hero_stats": ("win rate", "win_rate"),
            "hero_quality": ("win rate", "win_rate"),
        }
        if metric not in metric_names:
            raise ValueError(f"Métrica de ranking não suportada: {metric}")
        metric_name, field_name = metric_names[metric]
        ordered_entries = sorted(
            entries,
            key=lambda entry: getattr(entry, field_name),
            reverse=True,
        )

        if requested_hero is not None:
            position = next(
                index for index, entry in enumerate(ordered_entries, start=1)
                if entry.hero_id == requested_hero.hero_id
            )
            counter_names = {entry.hero_id: entry.name for entry in entries}
            counters = [
                counter_names[counter_id]
                for counter_id in requested_hero.counter_ids
                if counter_id in counter_names
            ][:3]
            counter_text = (
                f" Counters listados: {', '.join(counters)}."
                if counters
                else ""
            )
            if metric == "hero_quality":
                average_win_rate = sum(entry.win_rate for entry in entries) / len(entries)
                difference = requested_hero.win_rate - average_win_rate
                if difference >= 0.01:
                    assessment = "acima da média de win rate"
                elif difference <= -0.01:
                    assessment = "abaixo da média de win rate"
                else:
                    assessment = "próximo da média de win rate"
                return (
                    f"Pelos dados do ranking oficial, {requested_hero.name} está "
                    f"{assessment} ({self._percent(average_win_rate)}). "
                    f"Win rate: {self._percent(requested_hero.win_rate)}; "
                    f"pick rate: {self._percent(requested_hero.pick_rate)}; "
                    f"ban rate: {self._percent(requested_hero.ban_rate)}. "
                    f"Posição por win rate: {position}º. {update_note}"
                    f"{counter_text} Isso é uma indicação estatística, não uma "
                    "garantia de desempenho em todas as partidas."
                )
            return (
                f"{requested_hero.name} está em {position}º lugar por {metric_name} "
                f"no ranking oficial: win rate "
                f"{self._percent(requested_hero.win_rate)}, pick rate "
                f"{self._percent(requested_hero.pick_rate)} e ban rate "
                f"{self._percent(requested_hero.ban_rate)}. {update_note}"
                f"{counter_text}"
            )

        leaders = ordered_entries[:5]
        lines = [
            f"{position}. {entry.name} — {metric_name} "
            f"{self._percent(getattr(entry, field_name))}"
            for position, entry in enumerate(leaders, start=1)
        ]
        return (
            f"Top 5 do ranking oficial por {metric_name}:\n"
            + "\n".join(lines)
            + f"\n{update_note}"
        )

    def find_ranked_hero(self, question: str) -> RankedHero | None:
        return self._find_hero(question, self._get_entries())

    def _get_entries(self) -> list[RankedHero]:
        if self._cached_entries is not None and time.monotonic() < self._cache_expires_at:
            return self._cached_entries

        records: list[dict] = []
        total: int | None = None
        for page_index in range(1, MAX_PAGES + 1):
            payload = {
                "pageSize": PAGE_SIZE,
                "pageIndex": page_index,
                "filters": [
                    {"field": "bigrank", "operator": "eq", "value": "101"},
                    {"field": "match_type", "operator": "eq", "value": 0},
                ],
                "sorts": [
                    {
                        "data": {"field": "main_hero_win_rate", "order": "desc"},
                        "type": "sequence",
                    },
                    {
                        "data": {"field": "main_heroid", "order": "desc"},
                        "type": "sequence",
                    },
                ],
                "fields": FIELDS,
            }
            request = Request(
                RANK_API_URL,
                data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Origin": "https://www.mobilelegends.com",
                    "Referer": RANK_PAGE_URL,
                    "User-Agent": "ImperiumAIPrototype/1.0",
                },
                method="POST",
            )
            try:
                with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                    result = json.loads(response.read().decode("utf-8"))
            except HTTPError as exc:
                raise RankLookupError(
                    f"O serviço oficial respondeu com HTTP {exc.code}."
                ) from exc
            except (URLError, TimeoutError) as exc:
                raise RankLookupError(
                    "Não foi possível conectar ao serviço oficial."
                ) from exc
            except json.JSONDecodeError as exc:
                raise RankLookupError(
                    "O serviço oficial retornou uma resposta inválida."
                ) from exc

            try:
                if result["code"] != 0:
                    raise RankLookupError(
                        f"O serviço oficial recusou a consulta: {result['message']}."
                    )
                page_data = result["data"]
                total = int(page_data["total"])
                page_records = page_data["records"]
                if not isinstance(page_records, list):
                    raise TypeError("records não é uma lista")
                records.extend(page_records)
            except RankLookupError:
                raise
            except (KeyError, TypeError, ValueError) as exc:
                raise RankLookupError(
                    "A resposta do ranking oficial mudou de formato."
                ) from exc

            if len(records) >= total:
                break
        else:
            raise RankLookupError(
                "O ranking oficial contém mais páginas do que o limite suportado."
            )

        if not records:
            raise RankLookupError("O ranking oficial não retornou heróis.")

        try:
            entries = [self._parse_record(record) for record in records]
        except (KeyError, TypeError, ValueError) as exc:
            raise RankLookupError(
                "Os dados de heróis do ranking vieram incompletos."
            ) from exc

        self._cached_entries = entries
        self._cache_expires_at = time.monotonic() + CACHE_SECONDS
        return entries

    @staticmethod
    def _parse_record(record: dict) -> RankedHero:
        data = record["data"]
        hero_name = data["main_hero"]["data"]["name"]
        rates = (
            float(data["main_hero_appearance_rate"]),
            float(data["main_hero_win_rate"]),
            float(data["main_hero_ban_rate"]),
        )
        if not all(math.isfinite(rate) and 0 <= rate <= 1 for rate in rates):
            raise ValueError("Taxa fora do intervalo esperado")
        counters = tuple(
            int(counter["heroid"])
            for counter in data.get("sub_hero", [])
            if "heroid" in counter
        )
        return RankedHero(
            hero_id=int(data["main_heroid"]),
            name=str(hero_name),
            pick_rate=rates[0],
            win_rate=rates[1],
            ban_rate=rates[2],
            updated_at=int(record["_updatedAt"]),
            counter_ids=counters,
        )

    @staticmethod
    def _percent(value: float) -> str:
        return f"{value * 100:.2f}%"

    @staticmethod
    def _format_update_time(entries: list[RankedHero]) -> str:
        updated_at = max(entry.updated_at for entry in entries)
        return datetime.fromtimestamp(updated_at / 1000).astimezone().strftime(
            "%d-%m-%Y %H:%M"
        )

    @staticmethod
    def _find_hero(question: str, entries: list[RankedHero]) -> RankedHero | None:
        question_words = normalize_text(question).split()
        question_word_set = set(question_words)
        matches = [
            entry
            for entry in entries
            if set(normalize_text(entry.name).split()).issubset(question_word_set)
        ]
        if matches:
            return max(matches, key=lambda entry: len(entry.name))

        fuzzy_matches: list[tuple[int, int, RankedHero]] = []
        for entry in entries:
            remaining_words = question_words.copy()
            exact_word_count = 0
            for hero_word in normalize_text(entry.name).split():
                if hero_word in remaining_words:
                    remaining_words.remove(hero_word)
                    exact_word_count += 1
                    continue
                if len(hero_word) < 4:
                    break
                typo_matches = [
                    word
                    for word in remaining_words
                    if len(word) >= 4 and is_single_typo(word, hero_word)
                ]
                if not typo_matches:
                    break
                matched_word = min(
                    typo_matches,
                    key=lambda word: abs(len(word) - len(hero_word)),
                )
                remaining_words.remove(matched_word)
            else:
                fuzzy_matches.append(
                    (exact_word_count, len(entry.name), entry)
                )

        if not fuzzy_matches:
            return None
        return max(fuzzy_matches, key=lambda match: match[:2])[2]
