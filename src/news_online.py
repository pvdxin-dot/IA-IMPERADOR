"""Consulta manchetes recentes da seção Terra Gente."""

from dataclasses import dataclass
from html.parser import HTMLParser
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen

TERRA_GENTE_URL = "https://www.terra.com.br/diversao/gente/"
TERRA_HOSTS = {"terra.com.br", "www.terra.com.br"}
REQUEST_TIMEOUT_SECONDS = 15
CACHE_SECONDS = 300
MAX_HEADLINES = 5


class TerraNewsLookupError(RuntimeError):
    """Falha explícita ao consultar as manchetes da seção Terra Gente."""


@dataclass(frozen=True)
class TerraHeadline:
    title: str
    url: str


class _TerraHeadlinesParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.headlines: list[TerraHeadline] = []
        self._active_url: str | None = None
        self._heading_depth = 0
        self._title_parts: list[str] = []

    def handle_starttag(
        self,
        tag: str,
        attrs: list[tuple[str, str | None]],
    ) -> None:
        attributes = dict(attrs)
        if tag == "h3":
            self._heading_depth += 1
        elif tag == "a" and self._active_url is None:
            href = attributes.get("href")
            if href:
                self._active_url = _canonical_article_url(href)
                self._title_parts = []

    def handle_data(self, data: str) -> None:
        if self._active_url is not None and self._heading_depth:
            self._title_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "h3":
            self._heading_depth = max(0, self._heading_depth - 1)
        elif tag == "a" and self._active_url is not None:
            title = " ".join(" ".join(self._title_parts).split())
            if title:
                self.headlines.append(TerraHeadline(title, self._active_url))
            self._active_url = None
            self._title_parts = []


class TerraNewsClient:
    def __init__(self) -> None:
        self._cached_headlines: list[TerraHeadline] | None = None
        self._cache_expires_at = 0.0

    def answer(self) -> str:
        headlines = self._get_headlines()
        return (
            "Manchetes recentes de Terra Gente:\n"
            + "\n".join(
                f"- [{headline.title}]({headline.url})"
                for headline in headlines
            )
            + "\nAs manchetes podem mudar; consulte a página para atualizações."
        )

    def _get_headlines(self) -> list[TerraHeadline]:
        if (
            self._cached_headlines is not None
            and time.monotonic() < self._cache_expires_at
        ):
            return self._cached_headlines

        parser = _TerraHeadlinesParser()
        parser.feed(self._fetch_html())
        headlines: list[TerraHeadline] = []
        seen_urls = set()
        for headline in parser.headlines:
            if headline.url not in seen_urls:
                headlines.append(headline)
                seen_urls.add(headline.url)
            if len(headlines) == MAX_HEADLINES:
                break
        if not headlines:
            raise TerraNewsLookupError(
                "A página não retornou manchetes válidas da seção Terra Gente."
            )

        self._cached_headlines = headlines
        self._cache_expires_at = time.monotonic() + CACHE_SECONDS
        return headlines

    @staticmethod
    def _fetch_html() -> str:
        request = Request(
            TERRA_GENTE_URL,
            headers={"User-Agent": "ImperiumAIPrototype/1.0"},
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            raise TerraNewsLookupError(
                f"O Terra respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise TerraNewsLookupError(
                "Não foi possível conectar à página de notícias do Terra."
            ) from exc
        except UnicodeDecodeError as exc:
            raise TerraNewsLookupError(
                "A página do Terra retornou uma codificação inválida."
            ) from exc


def _canonical_article_url(href: str) -> str | None:
    try:
        parsed = urlsplit(urljoin(TERRA_GENTE_URL, href.strip()))
    except ValueError:
        return None
    if (
        parsed.scheme != "https"
        or parsed.hostname not in TERRA_HOSTS
        or not parsed.path.startswith("/diversao/gente/")
        or parsed.path.rstrip("/") == "/diversao/gente"
    ):
        return None
    return f"https://{parsed.hostname}{parsed.path}"
