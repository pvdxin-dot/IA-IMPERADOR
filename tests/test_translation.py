import json
import unittest
from unittest.mock import patch

from src.translation import (
    TranslationClient,
    TranslationError,
    detect_supported_language,
)


class _FakeResponse:
    def __init__(self, value):
        self.value = json.dumps(value).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        return self.value


class TranslationTests(unittest.TestCase):
    def test_detects_english_and_spanish_without_misclassifying_portuguese(self):
        self.assertEqual(
            detect_supported_language("Hello, can you tell me a joke?"),
            "en",
        )
        self.assertEqual(
            detect_supported_language("Hola, ¿sabes qué es MLBB?"),
            "es",
        )
        self.assertEqual(
            detect_supported_language("Qual o win rate da Masha?"),
            "pt",
        )
        self.assertEqual(
            detect_supported_language("Cotação do dólar"),
            "pt",
        )
        self.assertEqual(detect_supported_language("Que?"), "pt")

    def test_translates_english_input_and_preserves_links_and_mentions(self):
        client = TranslationClient(base_url="https://translator.example")
        with patch(
            "src.translation.urlopen",
            return_value=_FakeResponse(
                {
                    "translatedText": (
                        "Qual o site? ZXQIMPERIUMTOKEN0QXZ "
                        "ZXQIMPERIUMTOKEN1QXZ ZXQIMPERIUMTOKEN2QXZ"
                    )
                }
            ),
        ) as urlopen:
            translated, language = client.to_portuguese(
                "What is the site? https://example.com <@!123> <@&456>"
            )

        self.assertEqual(language, "en")
        self.assertEqual(
            translated,
            "Qual o site? https://example.com <@!123> <@&456>",
        )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://translator.example/translate")
        self.assertEqual(
            json.loads(request.data.decode("utf-8"))["target"],
            "pt",
        )

    def test_translates_response_into_spanish(self):
        client = TranslationClient(base_url="https://translator.example")
        with patch(
            "src.translation.urlopen",
            return_value=_FakeResponse({"translatedText": "Hola"}),
        ):
            self.assertEqual(client.from_portuguese("Olá", "es"), "Hola")

    def test_surfaces_invalid_translation_response(self):
        client = TranslationClient(base_url="https://translator.example")
        with patch(
            "src.translation.urlopen",
            return_value=_FakeResponse({"unexpected": "value"}),
        ):
            with self.assertRaises(TranslationError):
                client.translate("Hello", "en", "pt")

    def test_rejects_translation_that_damages_a_link(self):
        client = TranslationClient(base_url="https://translator.example")
        with patch(
            "src.translation.urlopen",
            return_value=_FakeResponse({"translatedText": "Qual o site?"}),
        ):
            with self.assertRaises(TranslationError):
                client.translate("What is the site? https://example.com", "en", "pt")


if __name__ == "__main__":
    unittest.main()
