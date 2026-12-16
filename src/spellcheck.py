"""Correção ortográfica local para texto gerado em português."""

import re

from spellchecker import SpellChecker

WORD_PATTERN = re.compile(r"[^\W\d_]+", re.UNICODE)


class PortugueseSpellCorrector:
    def __init__(self, known_text: str) -> None:
        self._spell = SpellChecker(language="pt", distance=1)
        self._protected_words = {"unk"}
        self._correction_cache: dict[str, str | None] = {}

        for match in WORD_PATTERN.finditer(known_text):
            word = match.group()
            normalized = word.casefold()
            if (
                word[0].isupper()
                and not word.isupper()
                and not self._spell.known([normalized])
            ):
                self._protected_words.add(normalized)

    def correct(self, text: str) -> str:
        return WORD_PATTERN.sub(self._correct_word, text)

    def _correct_word(self, match: re.Match[str]) -> str:
        original = match.group()
        normalized = original.casefold()
        if (
            len(normalized) < 4
            or normalized in self._protected_words
            or self._spell.known([normalized])
        ):
            return original

        if normalized not in self._correction_cache:
            self._correction_cache[normalized] = self._spell.correction(normalized)
        correction = self._correction_cache[normalized]
        if not correction or correction.casefold() == normalized:
            return original
        if original.isupper():
            return correction.upper()
        if original[0].isupper():
            return correction[0].upper() + correction[1:]
        return correction
