"""Tradução externa opcional para consultas em inglês e espanhol."""

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .retrieval import normalize_text

DEFAULT_TRANSLATION_URL = "https://translate.argosopentech.com"
REQUEST_TIMEOUT_SECONDS = 12
SUPPORTED_LANGUAGES = {"en", "es"}
PROTECTED_TEXT_PATTERN = re.compile(
    r"https?://[^\s<>]+|www\.[^\s<>]+|<@(?:!|&)?\d+>|<#[0-9]+>",
    re.IGNORECASE,
)
ENGLISH_MARKERS = {
    "are", "can", "could", "do", "does", "hello", "hey", "how", "is",
    "joke", "please", "tell", "thanks", "the", "what", "when", "where",
    "who", "why", "with", "you", "your",
}
SPANISH_MARKERS = {
    "adios", "ayuda", "buenas", "bueno", "como", "cuenta", "dime", "eres",
    "gracias", "hola", "puedes", "quieres", "sabes", "tienes", "usted",
    "ustedes", "vamos", "que", "quien", "por", "favor", "esta",
}
PORTUGUESE_MARKERS = {
    "a", "ajuda", "as", "boa", "bom", "como", "com", "conta", "da",
    "das", "de", "diga", "diz", "do", "dos", "em", "esta", "estou", "o", "os",
    "obrigado", "obrigada", "oi", "ola", "nao", "para", "qual", "quais",
    "que", "uma", "voce", "voces",
}
LANGUAGE_ERROR_MESSAGES = {
    "en": "The translation service is unavailable right now. Please try again later or ask in Portuguese.",
    "es": "El servicio de traducción no está disponible ahora. Inténtalo más tarde o pregunta en portugués.",
    "pt": "O serviço de tradução está indisponível agora. Tente novamente mais tarde.",
}


class TranslationError(RuntimeError):
    """Falha explícita na detecção ou tradução da mensagem."""


def detect_supported_language(text: str) -> str:
    normalized = normalize_text(text)
    if not normalized:
        return "pt"

    raw_lower = text.casefold()
    words = set(normalized.split())
    if "¿" in text or "¡" in text or "ñ" in raw_lower:
        return "es"
    english_score = len(words.intersection(ENGLISH_MARKERS))
    spanish_score = len(words.intersection(SPANISH_MARKERS))
    portuguese_score = len(words.intersection(PORTUGUESE_MARKERS))
    if (
        portuguese_score > english_score
        and portuguese_score > spanish_score
    ):
        return "pt"
    if (
        spanish_score >= 1
        and spanish_score > english_score
        and spanish_score > portuguese_score
    ):
        return "es"
    if (
        english_score >= 1
        and english_score > spanish_score
        and english_score > portuguese_score
    ):
        return "en"
    return "pt"


class TranslationClient:
    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        timeout: float = REQUEST_TIMEOUT_SECONDS,
    ) -> None:
        self.base_url = (
            base_url
            or os.environ.get(
                "IMPERIUM_TRANSLATE_URL",
                DEFAULT_TRANSLATION_URL,
            )
        ).rstrip("/")
        self.api_key = api_key or os.environ.get("IMPERIUM_TRANSLATE_API_KEY")
        self.timeout = timeout

    def to_portuguese(self, text: str) -> tuple[str, str]:
        language = self.detect_language(text)
        if language == "pt":
            return text, language
        return self.translate(text, language, "pt"), language

    @staticmethod
    def detect_language(text: str) -> str:
        return detect_supported_language(text)

    def from_portuguese(self, text: str, language: str) -> str:
        if language not in SUPPORTED_LANGUAGES:
            return text
        return self.translate(text, "pt", language)

    def translate(self, text: str, source: str, target: str) -> str:
        if not text.strip():
            return text
        if source not in SUPPORTED_LANGUAGES | {"pt"}:
            raise TranslationError(f"Idioma de origem não suportado: {source}")
        if target not in SUPPORTED_LANGUAGES | {"pt"}:
            raise TranslationError(f"Idioma de destino não suportado: {target}")

        protected_values = []

        def protect(match: re.Match[str]) -> str:
            protected_values.append(match.group(0))
            return f"ZXQIMPERIUMTOKEN{len(protected_values) - 1}QXZ"

        protected_text = PROTECTED_TEXT_PATTERN.sub(protect, text)
        payload = {
            "q": protected_text,
            "source": source,
            "target": target,
            "format": "text",
        }
        if self.api_key:
            payload["api_key"] = self.api_key
        request = Request(
            f"{self.base_url}/translate",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "ImperiumAI/1.0",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                body = response.read().decode("utf-8")
        except (HTTPError, URLError, TimeoutError, OSError) as exc:
            raise TranslationError(
                f"Falha ao consultar o serviço de tradução: {exc}"
            ) from exc

        try:
            result = json.loads(body)
        except json.JSONDecodeError as exc:
            raise TranslationError(
                "O serviço de tradução retornou JSON inválido."
            ) from exc
        translated = result.get("translatedText") if isinstance(result, dict) else None
        if not isinstance(translated, str) or not translated.strip():
            raise TranslationError(
                "O serviço de tradução não retornou texto traduzido."
            )
        for index, value in enumerate(protected_values):
            token = f"ZXQIMPERIUMTOKEN{index}QXZ"
            if token not in translated:
                raise TranslationError(
                    "O serviço de tradução alterou um link ou menção; "
                    "a resposta foi interrompida para preservar o endereço."
                )
            translated = translated.replace(token, value)
        return re.sub(r"\s+", " ", translated).strip()
