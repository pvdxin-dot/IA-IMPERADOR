"""Consulta os links sociais publicados no site da comunidade IMPERIUMz."""

from html.parser import HTMLParser
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

if __package__:
    from .retrieval import normalize_text
else:
    from retrieval import normalize_text

SOCIALS_PAGE_URL = "https://imperiumz.onrender.com/"
REQUEST_TIMEOUT_SECONDS = 15
CACHE_SECONDS = 300


class SocialLookupError(RuntimeError):
    """Falha explícita ao consultar ou interpretar os links sociais do site."""


def social_question_for_community(question: str) -> bool:
    normalized = normalize_text(question)
    has_social_context = any(
        term in normalized
        for term in ("rede", "social", "discord", "tiktok", "youtube", "instagram", "encontrar")
    )
    has_community_context = any(
        term in normalized
        for term in ("imperiumz", "imperium", "nossa", "nosso", "comunidade", "voces")
    )
    return has_social_context and has_community_context


class _SocialLinksParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.links: list[tuple[str, str]] = []
        self._social_section_depth = 0
        self._active_link: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        if tag == "section":
            classes = (attributes.get("class") or "").split()
            if self._social_section_depth or "links" in classes:
                self._social_section_depth += 1
        if tag == "a" and self._social_section_depth:
            href = attributes.get("href")
            if href:
                self._active_link = href

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._active_link is not None:
            href = self._active_link
            self._active_link = None
            link = _canonical_social_link(href)
            if link is not None:
                self.links.append(link)
        elif tag == "section" and self._social_section_depth:
            self._social_section_depth -= 1


class SocialClient:
    def __init__(self) -> None:
        self._cached_links: list[tuple[str, str]] | None = None
        self._cache_expires_at = 0.0

    def answer(self) -> str:
        links = self._get_links()
        return (
            "No site da IMPERIUMz, a seção “Onde nos encontrar” lista:\n"
            + "\n".join(f"- {name}: {url}" for name, url in links)
            + f"\nFonte: {SOCIALS_PAGE_URL}"
        )

    def _get_links(self) -> list[tuple[str, str]]:
        if (
            self._cached_links is not None
            and time.monotonic() < self._cache_expires_at
        ):
            return self._cached_links

        parser = _SocialLinksParser()
        parser.feed(self._fetch_html())
        links = []
        seen_platforms = set()
        for name, url in parser.links:
            if name not in seen_platforms:
                links.append((name, url))
                seen_platforms.add(name)
        if not links:
            raise SocialLookupError(
                "A seção de redes sociais não contém links válidos."
            )

        self._cached_links = links
        self._cache_expires_at = time.monotonic() + CACHE_SECONDS
        return links

    @staticmethod
    def _fetch_html() -> str:
        request = Request(
            SOCIALS_PAGE_URL,
            headers={"User-Agent": "ImperiumAIPrototype/1.0"},
        )
        try:
            with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8")
        except HTTPError as exc:
            raise SocialLookupError(
                f"O site da IMPERIUMz respondeu com HTTP {exc.code}."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise SocialLookupError(
                "Não foi possível conectar ao site da IMPERIUMz."
            ) from exc
        except UnicodeDecodeError as exc:
            raise SocialLookupError(
                "O site da IMPERIUMz retornou um HTML com codificação inválida."
            ) from exc


def _canonical_social_link(href: str) -> tuple[str, str] | None:
    lines = href.strip().splitlines()
    if not lines:
        return None
    first_line = lines[0]
    try:
        parsed = urlsplit(first_line)
    except ValueError:
        return None
    if parsed.scheme != "https" or not parsed.hostname:
        return None

    hostname = parsed.hostname.casefold()
    if hostname == "discord.gg" or hostname.endswith(".discord.com") or hostname == "discord.com":
        name = "Discord"
    elif hostname == "tiktok.com" or hostname.endswith(".tiktok.com"):
        name = "TikTok"
    elif hostname == "youtube.com" or hostname.endswith(".youtube.com") or hostname == "youtu.be":
        name = "YouTube"
    elif hostname == "instagram.com" or hostname.endswith(".instagram.com"):
        name = "Instagram"
    elif hostname in {"x.com", "twitter.com"} or hostname.endswith(".x.com") or hostname.endswith(".twitter.com"):
        name = "X"
    else:
        return None

    return name, f"https://{hostname}{parsed.path}"
