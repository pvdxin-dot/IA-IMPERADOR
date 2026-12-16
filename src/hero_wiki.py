"""Consulta o catálogo e guias públicos de heróis da wiki de MLBB."""

from dataclasses import dataclass
from html.parser import HTMLParser
import json
import logging
import re
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .retrieval import is_single_typo, normalize_text
else:
    from retrieval import is_single_typo, normalize_text

FANDOM_API_URL = "https://mobile-legends.fandom.com/api.php"
FANDOM_ROSTER_PAGE = "https://mobile-legends.fandom.com/wiki/List_of_heroes"
LOCAL_HERO_ROSTER_PATH = (
    Path(__file__).resolve().parents[1] / "data" / "herois_mlbb.txt"
)
REQUEST_TIMEOUT_SECONDS = 15
ROSTER_CACHE_SECONDS = 21600
GUIDE_CACHE_SECONDS = 21600
MAX_GUIDE_TEXT_LENGTH = 500
MAX_HERO_SUMMARY_LENGTH = 600
HERO_CONTEXT_WORDS = {
    "heroi", "herois", "personagem", "personagens", "hero", "heroes",
    "character", "characters", "mlbb",
}
HERO_IDENTIFICATION_PREFIXES = (
    "quem e",
    "quem foi",
    "quem seria",
    "o que e",
    "fale sobre",
    "fala sobre",
    "me fale sobre",
    "me fala sobre",
    "me conte sobre",
    "me conta sobre",
    "perfil do",
    "perfil da",
    "informacoes sobre",
    "who is",
    "who was",
    "tell me about",
    "quien es",
    "quien fue",
    "cuentame quien es",
)
SELF_IDENTIFICATION_WORDS = {
    "bot", "imperium", "imperiumai", "ia", "tu", "vc", "voce",
}
HERO_QUALITY_PHRASES = (
    "e bom", "e boa", "e forte", "e melhor", "ta bom", "ta boa",
    "esta bom", "esta boa", "vale a pena", "vale usar", "compensa",
    "recomendavel", "recomenda", "bons no meta", "boas no meta",
    "personagem bom", "personagem boa", "herois bons", "herois boas",
    "sao bons", "sao boas", "good hero", "worth using", "is good",
    "is strong", "e muito bom", "e muito boa", "e realmente bom",
    "e realmente boa", "ta muito forte", "esta muito forte", "presta",
    "ele e bom", "ela e boa", "ele e forte", "ela e forte",
    "ele presta", "ela presta", "bom", "boa", "forte", "fraco", "fraca",
)
HERO_COMBO_TERMS = {
    "combo", "combos", "sinergia", "sinergias", "aliado", "aliados",
    "dupla", "duplas", "duo", "duos", "companheiro", "companheiros",
    "team", "teams", "teamup", "synergy",
}
logger = logging.getLogger(__name__)


def is_hero_quality_question(question: str) -> bool:
    normalized = f" {normalize_text(question)} "
    return any(f" {phrase} " in normalized for phrase in HERO_QUALITY_PHRASES)


def is_hero_combo_question(question: str) -> bool:
    words = set(normalize_text(question).split())
    return bool(words.intersection(HERO_COMBO_TERMS)) or any(
        phrase in normalize_text(question)
        for phrase in (
            "jogar junto",
            "sequencia de habilidades",
            "sequencia de skills",
            "ordem das habilidades",
            "ordem das skills",
            "combo de habilidades",
            "skill combo",
        )
    )


def question_mentions_hero_context(question: str) -> bool:
    return bool(set(normalize_text(question).split()).intersection(HERO_CONTEXT_WORDS))


def is_hero_identification_question(question: str) -> bool:
    normalized = normalize_text(question)
    for prefix in HERO_IDENTIFICATION_PREFIXES:
        if normalized == prefix or not normalized.startswith(f"{prefix} "):
            continue
        subject_words = set(normalized[len(prefix):].split())
        if not subject_words.intersection(SELF_IDENTIFICATION_WORDS):
            return True
    return False


class HeroWikiLookupError(RuntimeError):
    """Falha ao consultar o catálogo ou os guias de heróis."""


@dataclass(frozen=True)
class WikiHero:
    name: str
    page: str
    release_date: str | None = None


def load_local_hero_roster(
    path: str | Path = LOCAL_HERO_ROSTER_PATH,
) -> tuple[WikiHero, ...]:
    try:
        rows = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except OSError as exc:
        raise HeroWikiLookupError(
            f"Não foi possível ler o catálogo local de heróis: {exc}"
        ) from exc

    heroes = []
    seen_names = set()
    seen_ids = set()
    for line_number, row in enumerate(rows, start=1):
        if not row.strip():
            continue
        parts = row.split("|", maxsplit=2)
        if len(parts) != 3:
            raise HeroWikiLookupError(
                f"Registro inválido no catálogo local, linha {line_number}."
            )
        identifier, name, release_date = (part.strip() for part in parts)
        normalized_name = normalize_text(name)
        if (
            len(identifier) != 3
            or not identifier.isdigit()
            or not name
            or not release_date
            or identifier in seen_ids
            or normalized_name in seen_names
        ):
            raise HeroWikiLookupError(
                f"Registro inválido no catálogo local, linha {line_number}."
            )
        seen_ids.add(identifier)
        seen_names.add(normalized_name)
        heroes.append(WikiHero(name, name, release_date))

    if not heroes:
        raise HeroWikiLookupError("O catálogo local de heróis está vazio.")
    return tuple(heroes)


def _merge_hero_rosters(
    online_heroes: tuple[WikiHero, ...],
    local_heroes: tuple[WikiHero, ...],
) -> tuple[WikiHero, ...]:
    local_by_name = {
        normalize_text(hero.name): hero
        for hero in local_heroes
    }
    merged = []
    seen_names = set()
    for hero in online_heroes:
        normalized_name = normalize_text(hero.name)
        if normalized_name in seen_names:
            continue
        local_hero = local_by_name.get(normalized_name)
        merged.append(
            WikiHero(
                name=hero.name,
                page=hero.page,
                release_date=(
                    local_hero.release_date if local_hero is not None else None
                ),
            )
        )
        seen_names.add(normalized_name)
    for hero in local_heroes:
        normalized_name = normalize_text(hero.name)
        if normalized_name not in seen_names:
            merged.append(hero)
            seen_names.add(normalized_name)
    return tuple(merged)


@dataclass(frozen=True)
class HeroComboInfo:
    team_up: str
    skill_tactics: str


class _HeroRosterParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._table_depth = 0
        self._in_hero_table = False
        self._in_row = False
        self._row_hero_found = False
        self._row_hero: WikiHero | None = None
        self.heroes: list[WikiHero] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        attributes = dict(attrs)
        if tag == "table":
            if attributes.get("id") == "tpt-1":
                self._in_hero_table = True
                self._table_depth = 1
            elif self._in_hero_table:
                self._table_depth += 1
            return
        if not self._in_hero_table or not self._table_depth:
            return
        if tag == "tr":
            self._in_row = True
            self._row_hero_found = False
            self._row_hero = None
        elif tag == "a" and self._in_row and not self._row_hero_found:
            href = attributes.get("href") or ""
            title = attributes.get("title")
            if href.startswith("/wiki/") and title:
                page = urlsplit(href).path.removeprefix("/wiki/").strip("/")
                if page:
                    self._row_hero = WikiHero(title.strip(), page)
                    self._row_hero_found = True

    def handle_endtag(self, tag: str) -> None:
        if not self._in_hero_table:
            return
        if tag == "tr" and self._in_row:
            if self._row_hero is not None:
                self.heroes.append(self._row_hero)
            self._in_row = False
            self._row_hero = None
        elif tag == "table":
            self._table_depth -= 1
            if self._table_depth <= 0:
                self._in_hero_table = False


class _WikiSectionsParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: dict[str, list[str]] = {}
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._active_section: str | None = None
        self._ignored_depth = 0

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag in {"script", "style"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag in {"h2", "h3", "h4"}:
            self._heading_tag = tag
            self._heading_parts = []

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        if self._heading_tag is not None:
            self._heading_parts.append(data)
        elif self._active_section is not None:
            self.sections.setdefault(self._active_section, []).append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if tag == self._heading_tag and self._heading_tag is not None:
            heading = normalize_text(" ".join(self._heading_parts))
            self._active_section = heading or None
            self._heading_tag = None
            self._heading_parts = []

    def section_text(self, *headings: str) -> str:
        parts = [
            " ".join(self.sections.get(normalize_text(heading), []))
            for heading in headings
        ]
        text = " ".join(" ".join(parts).split())
        text = re.sub(r"\s+([,.;:!?])", r"\1", text)
        if not any(char.isalpha() for char in normalize_text(text)):
            return ""
        return text[:MAX_GUIDE_TEXT_LENGTH].rstrip()


class _HeroIntroParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.paragraphs: list[str] = []
        self._intro_active = True
        self._in_paragraph = False
        self._paragraph_parts: list[str] = []
        self._ignored_depth = 0

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag in {"script", "style"}:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag == "h2":
            self._intro_active = False
        elif tag == "p" and self._intro_active:
            self._in_paragraph = True
            self._paragraph_parts = []

    def handle_data(self, data: str) -> None:
        if self._in_paragraph and not self._ignored_depth:
            self._paragraph_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if tag == "p" and self._in_paragraph:
            paragraph = " ".join(" ".join(self._paragraph_parts).split())
            paragraph = re.sub(r"\[\d+\]", "", paragraph).strip()
            if paragraph:
                self.paragraphs.append(paragraph)
            self._in_paragraph = False
            self._paragraph_parts = []

    def summary(self) -> str:
        text = " ".join(self.paragraphs[:2])
        return text[:MAX_HERO_SUMMARY_LENGTH].rstrip()


class HeroWikiClient:
    def __init__(self) -> None:
        self._cached_roster: tuple[WikiHero, ...] | None = None
        self._roster_expires_at = 0.0
        self._cached_summaries: dict[str, tuple[float, str]] = {}
        self._cached_guides: dict[str, tuple[float, HeroComboInfo]] = {}

    def list_heroes(self) -> tuple[WikiHero, ...]:
        if (
            self._cached_roster is not None
            and time.monotonic() < self._roster_expires_at
        ):
            return self._cached_roster

        local_heroes = load_local_hero_roster()
        try:
            payload = self._request_api(
                {
                    "action": "parse",
                    "page": "List_of_heroes",
                    "prop": "text",
                    "format": "json",
                }
            )
            html = self._parse_html(payload, "List_of_heroes")
            parser = _HeroRosterParser()
            parser.feed(html)
            online_heroes = tuple(parser.heroes)
            if not online_heroes:
                raise HeroWikiLookupError(
                    "A lista da wiki não retornou nomes de heróis reconhecíveis."
                )
            heroes = _merge_hero_rosters(online_heroes, local_heroes)
        except HeroWikiLookupError as exc:
            logger.warning(
                "A lista online de heróis falhou; usando o catálogo local: %s",
                exc,
            )
            heroes = local_heroes
        self._cached_roster = heroes
        self._roster_expires_at = time.monotonic() + ROSTER_CACHE_SECONDS
        return heroes

    def find_hero(self, question: str) -> WikiHero | None:
        question_words = set(normalize_text(question).split())
        exact_matches = [
            hero
            for hero in self.list_heroes()
            if set(normalize_text(hero.name).split()).issubset(question_words)
        ]
        if exact_matches:
            return max(exact_matches, key=lambda hero: len(hero.name))

        fuzzy_matches = []
        for hero in self.list_heroes():
            remaining_words = list(question_words)
            exact_word_count = 0
            for hero_word in normalize_text(hero.name).split():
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
                remaining_words.remove(typo_matches[0])
            else:
                fuzzy_matches.append((exact_word_count, len(hero.name), hero))
        return max(fuzzy_matches, key=lambda match: match[:2])[2] if fuzzy_matches else None

    def format_hero_list(self) -> str:
        heroes = self.list_heroes()
        names = ", ".join(hero.name for hero in heroes)
        return (
            f"Heróis reconhecidos no catálogo ({len(heroes)}): {names}. "
            "O catálogo combina a lista local e a lista online da wiki."
        )

    def get_hero_summary(self, hero: WikiHero) -> str:
        cached = self._cached_summaries.get(hero.page)
        if cached is not None and time.monotonic() < cached[0]:
            return cached[1]

        payload = self._request_api(
            {
                "action": "parse",
                "page": hero.page,
                "prop": "text",
                "format": "json",
            }
        )
        html = self._parse_html(payload, hero.page)
        if html is None:
            raise HeroWikiLookupError(
                f"A wiki não retornou a apresentação de {hero.name}."
            )
        parser = _HeroIntroParser()
        parser.feed(html)
        summary = parser.summary()
        self._cached_summaries[hero.page] = (
            time.monotonic() + GUIDE_CACHE_SECONDS,
            summary,
        )
        return summary

    def get_combo_info(self, hero: WikiHero) -> HeroComboInfo:
        cached = self._cached_guides.get(hero.page)
        if cached is not None and time.monotonic() < cached[0]:
            return cached[1]

        guide_page = f"{hero.page}/Guide"
        payload = self._request_api(
            {
                "action": "parse",
                "page": guide_page,
                "prop": "text",
                "format": "json",
            }
        )
        html = self._parse_html(payload, guide_page, allow_missing=True)
        if html is None:
            info = HeroComboInfo("", "")
        else:
            parser = _WikiSectionsParser()
            parser.feed(html)
            info = HeroComboInfo(
                team_up=parser.section_text("Must team-up"),
                skill_tactics=parser.section_text(
                    "Tactics",
                    "Tips for Different Lanes",
                ),
            )
        self._cached_guides[hero.page] = (
            time.monotonic() + GUIDE_CACHE_SECONDS,
            info,
        )
        return info

    @staticmethod
    def _parse_html(
        payload: object,
        page: str,
        *,
        allow_missing: bool = False,
    ) -> str | None:
        if not isinstance(payload, dict):
            raise HeroWikiLookupError("A API da wiki retornou dados inválidos.")
        page_data = payload.get("parse")
        if not isinstance(page_data, dict):
            error = payload.get("error")
            if allow_missing and isinstance(error, dict) and error.get("code") in {
                "missingtitle",
                "invalidtitle",
            }:
                return None
            raise HeroWikiLookupError(
                f"A wiki não retornou o conteúdo esperado para {page}."
            )
        text = page_data.get("text")
        if not isinstance(text, dict) or not isinstance(text.get("*"), str):
            raise HeroWikiLookupError(
                f"A wiki retornou conteúdo inválido para {page}."
            )
        return text["*"]

    @staticmethod
    def _request_api(params: dict[str, str]) -> object:
        url = f"{FANDOM_API_URL}?{urlencode(params)}"
        request = Request(
            url,
            headers={
                "Accept": "application/json",
                "User-Agent": "ImperiumAIPrototype/1.0",
            },
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise HeroWikiLookupError(
                f"A wiki respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise HeroWikiLookupError(
                "Não foi possível conectar à wiki de heróis."
            ) from exc
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise HeroWikiLookupError(
                "A wiki retornou uma resposta inválida."
            ) from exc
