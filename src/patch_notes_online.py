"""Consulta resumida de buffs e nerfs nas notas recentes do MLBBHub."""

from dataclasses import dataclass
from html.parser import HTMLParser
import re
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .retrieval import is_single_typo, normalize_text
else:
    from retrieval import is_single_typo, normalize_text

MLBBHUB_PATCH_NOTES_URL = "https://mlbbhub.com/patch-notes"
MLBBHUB_ORIGIN = "https://mlbbhub.com"
REQUEST_TIMEOUT_SECONDS = 12
CACHE_SECONDS = 1800
MAX_PATCHES_TO_SEARCH = 5
MAX_CHANGE_SUMMARY_LENGTH = 420
ORIGINAL_PATCH_PATH = re.compile(
    r"/patch-notes/original/\d+(?:\.\d+)+(?:[a-z])?",
    re.IGNORECASE,
)
PATCH_VERSION_PATTERN = re.compile(
    r"\bpatch\s+(\d+(?:\.\d+)+(?:[a-z])?)",
    re.IGNORECASE,
)
PATCH_DATE_PATTERN = re.compile(r"\b([A-Z][a-z]+ \d{1,2}, \d{4})\b")
HERO_QUERY_STOP_WORDS = {
    "a", "as", "atual", "atualizacao", "atuais", "bang", "buff", "buffs",
    "com", "da", "das", "de", "diga", "do", "dos", "e", "em", "foi",
    "heroi", "herois", "historia", "legends", "lista", "listar",
    "alteracao", "alteracoes", "update", "updates", "mais",
    "me", "meta", "mlbb", "mobile", "mudanca", "mudancas", "nerf", "nerfs",
    "no", "nos", "notas", "o", "os", "para", "patch", "patches", "por",
    "qual", "quais", "recebeu", "recentes", "teve", "todas", "todos", "um",
    "uma",
}
PATCH_QUERY_ROOTS = ("buff", "nerf", "patch", "balance")


class PatchNotesLookupError(RuntimeError):
    """Falha ao consultar ou interpretar as notas de atualização."""


@dataclass(frozen=True)
class HeroPatchChange:
    name: str
    category: str
    details: str = ""


@dataclass(frozen=True)
class PatchUpdate:
    version: str
    date: str
    changes: tuple[HeroPatchChange, ...]


class _PatchIndexParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.urls: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        if tag != "a":
            return
        href = dict(attrs).get("href")
        if not href:
            return
        try:
            parsed = urlsplit(href)
        except ValueError:
            return
        if parsed.scheme or parsed.netloc or not ORIGINAL_PATCH_PATH.fullmatch(
            parsed.path
        ):
            return
        self.urls.append(urljoin(MLBBHUB_ORIGIN, parsed.path))


class _PatchPageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title_parts: list[str] = []
        self.text_parts: list[str] = []
        self.changes: list[HeroPatchChange] = []
        self.category: str | None = None
        self._title_active = False
        self._heading_tag: str | None = None
        self._heading_parts: list[str] = []
        self._hero_link_active = False
        self._hero_link_parts: list[str] = []
        self._hero_name: str | None = None
        self._hero_detail_parts: list[str] = []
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
        if tag == "title":
            self._title_active = True
        if tag in {"h2", "h3"}:
            self._flush_hero()
            self._heading_tag = tag
            self._heading_parts = []
        if tag == "a":
            href = dict(attrs).get("href") or ""
            try:
                path = urlsplit(href).path
            except ValueError:
                path = ""
            if path.startswith("/heroes/"):
                self._flush_hero()
                self._hero_link_active = True
                self._hero_link_parts = []

    def handle_data(self, data: str) -> None:
        if self._ignored_depth:
            return
        self.text_parts.append(data)
        if self._title_active:
            self.title_parts.append(data)
        if self._heading_tag is not None:
            self._heading_parts.append(data)
        if self._hero_link_active:
            self._hero_link_parts.append(data)
        if self._hero_name and self.category:
            self._hero_detail_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self._ignored_depth:
            self._ignored_depth -= 1
            return
        if self._ignored_depth:
            return
        if tag == "title":
            self._title_active = False
        if tag == "a" and self._hero_link_active:
            name = " ".join("".join(self._hero_link_parts).split())
            self._hero_name = name or None
            self._hero_link_active = False
            self._hero_link_parts = []
        if tag == self._heading_tag and self._heading_tag is not None:
            heading = normalize_text("".join(self._heading_parts))
            self._set_category(heading, self._heading_tag)
            self._heading_tag = None
            self._heading_parts = []

    def close(self) -> None:
        super().close()
        self._flush_hero()

    def _set_category(self, heading: str, tag: str) -> None:
        if "buff" in heading:
            self.category = "buff"
        elif "nerf" in heading:
            self.category = "nerf"
        elif "revamp" in heading:
            self.category = "revamp"
        elif "adjust" in heading:
            self.category = "adjust"
        elif tag == "h2":
            self.category = None

    def _flush_hero(self) -> None:
        if self._hero_name and self.category:
            details = " ".join(" ".join(self._hero_detail_parts).split())
            self.changes.append(
                HeroPatchChange(
                    self._hero_name,
                    self.category,
                    self._summarize_change(details),
                )
            )
        self._hero_name = None
        self._hero_detail_parts = []

    @staticmethod
    def _summarize_change(details: str) -> str:
        if len(details) <= MAX_CHANGE_SUMMARY_LENGTH:
            return details
        sentence_ends = [
            details.rfind(f"{punctuation} ", 0, MAX_CHANGE_SUMMARY_LENGTH)
            for punctuation in ".!?"
        ]
        boundary = max(sentence_ends)
        if boundary >= MAX_CHANGE_SUMMARY_LENGTH // 2:
            return details[:boundary + 1]
        shortened = details[:MAX_CHANGE_SUMMARY_LENGTH - 3].rsplit(" ", 1)[0]
        return f"{shortened}..."


class PatchNotesClient:
    def __init__(self) -> None:
        self._cached_patch_urls: list[str] | None = None
        self._index_cache_expires_at = 0.0
        self._cached_patches: dict[str, PatchUpdate] = {}

    def answer(self, question: str) -> str:
        patch_urls = self._get_patch_urls()
        requested_hero = self._requested_hero(question)
        if requested_hero:
            requested_category = self._requested_category(question)
            if requested_category is None:
                return self.answer_hero_history(requested_hero)
            searched = 0
            latest_change = None
            for url in patch_urls[:MAX_PATCHES_TO_SEARCH]:
                patch = self._get_patch(url)
                searched += 1
                change = self._find_hero_change(question, patch.changes)
                if change is not None and latest_change is None:
                    latest_change = (change, patch)
                if change is not None and (
                    requested_category is None
                    or change.category == requested_category
                ):
                    return self._format_hero_change(change, patch)
            if latest_change is not None and requested_category is not None:
                change, patch = latest_change
                return (
                    f"Não encontrei um {requested_category} para {change.name} "
                    f"nas {searched} atualizações recentes. A alteração mais "
                    f"recente que encontrei foi um "
                    f"{self._category_label(change.category)} no Patch "
                    f"{patch.version}."
                )
            return (
                f"Não encontrei mudança para {requested_hero.title()} nas "
                f"{searched} atualizações mais recentes do servidor original. "
                "Isso não garante que não tenha havido mudanças anteriores. "
                "A consulta cobre somente as notas recentes do servidor original."
            )

        latest_patch = self._get_patch(patch_urls[0])
        return self._format_latest_changes(question, latest_patch)

    def answer_hero_history(self, hero_name: str) -> str:
        history = self.hero_history(hero_name)
        if history:
            return self._format_hero_history(hero_name, history)
        return (
            f"Não encontrei buffs ou nerfs de {hero_name} nas "
            f"{MAX_PATCHES_TO_SEARCH} atualizações recentes do servidor original."
        )

    def hero_history(
        self,
        hero_name: str,
    ) -> tuple[tuple[HeroPatchChange, PatchUpdate], ...]:
        latest_by_category: dict[
            str, tuple[HeroPatchChange, PatchUpdate]
        ] = {}
        normalized_name = normalize_text(hero_name)
        for url in self._get_patch_urls()[:MAX_PATCHES_TO_SEARCH]:
            patch = self._get_patch(url)
            for change in patch.changes:
                if (
                    normalize_text(change.name) == normalized_name
                    and change.category in {"buff", "nerf"}
                    and change.category not in latest_by_category
                ):
                    latest_by_category[change.category] = (change, patch)
            if {"buff", "nerf"}.issubset(latest_by_category):
                break
        return tuple(latest_by_category.values())

    @staticmethod
    def _format_hero_history(
        hero_name: str,
        history: tuple[tuple[HeroPatchChange, PatchUpdate], ...],
    ) -> str:
        latest_by_category = {
            change.category: (change, patch)
            for change, patch in history
        }
        lines = []
        for category in ("buff", "nerf"):
            item = latest_by_category.get(category)
            if item is None:
                lines.append(
                    f"- {PatchNotesClient._category_label(category)}: "
                    f"não encontrado nas {MAX_PATCHES_TO_SEARCH} atualizações recentes."
                )
                continue
            change, patch = item
            date = f", {patch.date}" if patch.date else ""
            details = f" — {change.details}" if change.details else ""
            lines.append(
                f"- {PatchNotesClient._category_label(change.category)}"
                f"{details} (Patch {patch.version}{date})"
            )
        return (
            f"Alterações recentes de {hero_name} no servidor original:\n"
            + "\n".join(lines)
            + "\nA busca cobre as cinco atualizações mais recentes."
        )

    def _get_patch_urls(self) -> list[str]:
        if (
            self._cached_patch_urls is not None
            and time.monotonic() < self._index_cache_expires_at
        ):
            return self._cached_patch_urls

        parser = _PatchIndexParser()
        parser.feed(self._fetch_html(MLBBHUB_PATCH_NOTES_URL))
        patch_urls = list(dict.fromkeys(parser.urls))
        if not patch_urls:
            raise PatchNotesLookupError(
                "O índice não retornou notas do servidor original."
            )
        self._cached_patch_urls = patch_urls
        self._index_cache_expires_at = time.monotonic() + CACHE_SECONDS
        return patch_urls

    def _get_patch(self, url: str) -> PatchUpdate:
        cached_patch = self._cached_patches.get(url)
        if cached_patch is not None:
            return cached_patch

        parser = _PatchPageParser()
        parser.feed(self._fetch_html(url))
        parser.close()
        title = " ".join("".join(parser.title_parts).split())
        version_match = PATCH_VERSION_PATTERN.search(title)
        if version_match is None:
            raise PatchNotesLookupError(
                "A página de notas não contém uma versão de patch reconhecível."
            )
        visible_text = " ".join(" ".join(parser.text_parts).split())
        date_match = PATCH_DATE_PATTERN.search(visible_text)
        version = version_match.group(1)
        patch = PatchUpdate(
            version=version,
            date=date_match.group(1) if date_match else "",
            changes=tuple(parser.changes),
        )
        self._cached_patches[url] = patch
        return patch

    @staticmethod
    def _fetch_html(url: str) -> str:
        parsed_url = urlsplit(url)
        if parsed_url.scheme != "https" or parsed_url.hostname != "mlbbhub.com":
            raise PatchNotesLookupError("A fonte de notas não é permitida.")
        request = Request(
            url,
            headers={"User-Agent": "ImperiumAIPrototype/1.0"},
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            raise PatchNotesLookupError(
                f"O site de notas respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise PatchNotesLookupError(
                "Não foi possível conectar ao site de notas."
            ) from exc
        except UnicodeDecodeError as exc:
            raise PatchNotesLookupError(
                "O site de notas retornou uma codificação inválida."
            ) from exc

    @staticmethod
    def _requested_hero(question: str) -> str | None:
        candidates = [
            word
            for word in normalize_text(question).split()
            if len(word) >= 4
            and word not in HERO_QUERY_STOP_WORDS
            and not any(
                word.startswith(root)
                or is_single_typo(word, root)
                for root in PATCH_QUERY_ROOTS
            )
        ]
        if len(candidates) == 1:
            return candidates[0]
        return None

    @staticmethod
    def _requested_category(question: str) -> str | None:
        words = normalize_text(question).split()
        has_buff = any(
            word.startswith("buff") or is_single_typo(word, "buff")
            for word in words
        )
        has_nerf = any(
            word.startswith("nerf") or is_single_typo(word, "nerf")
            for word in words
        )
        if has_buff and has_nerf:
            return None
        if has_buff:
            return "buff"
        if has_nerf:
            return "nerf"
        return None

    @staticmethod
    def _find_hero_change(
        question: str,
        changes: tuple[HeroPatchChange, ...],
    ) -> HeroPatchChange | None:
        question_words = set(normalize_text(question).split())
        exact_matches = [
            change
            for change in changes
            if set(normalize_text(change.name).split()).issubset(question_words)
        ]
        if exact_matches:
            return max(exact_matches, key=lambda change: len(change.name))

        for change in changes:
            hero_words = normalize_text(change.name).split()
            remaining_words = list(question_words)
            for hero_word in hero_words:
                if hero_word in remaining_words:
                    remaining_words.remove(hero_word)
                    continue
                typo_matches = [
                    word
                    for word in remaining_words
                    if len(word) >= 4
                    and len(hero_word) >= 4
                    and is_single_typo(word, hero_word)
                ]
                if not typo_matches:
                    break
                remaining_words.remove(typo_matches[0])
            else:
                return change
        return None

    @staticmethod
    def _format_hero_change(
        change: HeroPatchChange,
        patch: PatchUpdate,
    ) -> str:
        date_text = f" ({patch.date})" if patch.date else ""
        details = f" — {change.details}" if change.details else ""
        return (
            f"{change.name} recebeu {PatchNotesClient._category_label(change.category)} "
            f"no Patch {patch.version} do servidor original{date_text}{details}."
        )

    @staticmethod
    def _category_label(category: str) -> str:
        return {
            "buff": "buff",
            "nerf": "nerf",
            "revamp": "revamp",
            "adjust": "ajuste",
        }[category]

    @staticmethod
    def _format_latest_changes(question: str, patch: PatchUpdate) -> str:
        words = set(normalize_text(question).split())
        wants_buffs = any(
            word.startswith("buff") or is_single_typo(word, "buff")
            for word in words
        )
        wants_nerfs = any(
            word.startswith("nerf") or is_single_typo(word, "nerf")
            for word in words
        )
        show_buffs = wants_buffs or not wants_nerfs
        show_nerfs = wants_nerfs or not wants_buffs
        sections = []
        if show_buffs:
            buffs = list(dict.fromkeys(
                change.name
                for change in patch.changes
                if change.category == "buff"
            ))
            sections.append("Buffs: " + (", ".join(buffs) if buffs else "nenhum listado"))
        if show_nerfs:
            nerfs = list(dict.fromkeys(
                change.name
                for change in patch.changes
                if change.category == "nerf"
            ))
            sections.append("Nerfs: " + (", ".join(nerfs) if nerfs else "nenhum listado"))

        date_text = f" ({patch.date})" if patch.date else ""
        summary = "; ".join(sections)
        return (
            f"Patch {patch.version} do servidor original{date_text} — {summary}. "
            "Os nomes acima são os heróis com alterações de balanceamento."
        )
