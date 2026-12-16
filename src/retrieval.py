"""Busca respostas próximas em um conjunto de diálogos."""

from dataclasses import dataclass
import math
import re
import unicodedata
from pathlib import Path

TOKEN_PATTERN = re.compile(r"[a-z0-9]+")
DIALOGUE_PATTERN = re.compile(
    r"(?ms)^Jogador: (.*?)\r?\nImperium: (.*?)(?=\r?\n\r?\nJogador:|\Z)"
)
STOP_WORDS = {
    "a", "acha", "ajuda", "ajudar", "ao", "aos", "as", "coisa", "coisas",
    "com", "confirmar", "conta", "contar", "curiosidade", "da", "das",
    "de", "diz", "dizer", "do", "dos", "duvida", "e", "em", "enrolar",
    "essa", "esse", "esta", "este", "eu", "falando", "fiquei", "geral",
    "me", "melhor", "mim", "nisso", "o", "opiniao", "os", "ou", "para",
    "pela", "pelo", "pergunta", "perguntar", "pode", "posso", "por",
    "pra", "pro", "qual", "quais", "que", "queria", "quero", "rapida",
    "responde", "responder", "saber", "sabe", "sem", "sobre", "tenho",
    "um", "uma", "umas", "uns", "voce", "voces",
}
TOKEN_ALIASES = {
    "consciente": "consciencia",
    "conscientes": "consciencia",
    "herois": "heroi",
    "elo": "rank",
    "ranqueada": "rank",
    "ranqueadas": "rank",
    "ranqueado": "rank",
    "ranqueados": "rank",
    "rotas": "rota",
}


@dataclass(frozen=True)
class Dialogue:
    question: str
    answer: str


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    without_accents = "".join(
        char for char in decomposed if not unicodedata.combining(char)
    )
    return " ".join(TOKEN_PATTERN.findall(without_accents))


def is_single_typo(word: str, expected: str) -> bool:
    if word == expected:
        return True
    if abs(len(word) - len(expected)) > 1:
        return False
    if len(word) != len(expected):
        shorter, longer = sorted((word, expected), key=len)
        short_index = long_index = mismatches = 0
        while short_index < len(shorter) and long_index < len(longer):
            if shorter[short_index] == longer[long_index]:
                short_index += 1
                long_index += 1
                continue
            mismatches += 1
            if mismatches > 1:
                return False
            long_index += 1
        return True

    differences = [
        index for index, (left, right) in enumerate(zip(word, expected))
        if left != right
    ]
    if len(differences) == 1:
        return True
    if len(differences) == 2 and differences[1] == differences[0] + 1:
        first, second = differences
        return word[first] == expected[second] and word[second] == expected[first]
    return False


def tokenize(text: str) -> frozenset[str]:
    tokens = set()
    words = TOKEN_PATTERN.findall(normalize_text(text))
    for index, token in enumerate(words):
        if (
            token == "ia"
            and index + 1 < len(words)
            and len(words[index + 1]) > 3
            and words[index + 1].endswith("r")
        ):
            continue
        if token not in STOP_WORDS:
            tokens.add(TOKEN_ALIASES.get(token, token))
    return frozenset(tokens)


def load_dialogues(path: Path) -> list[Dialogue]:
    text = path.read_text(encoding="utf-8-sig").strip()
    dialogues = [
        Dialogue(question.strip(), answer.strip())
        for question, answer in DIALOGUE_PATTERN.findall(text)
    ]
    if not dialogues:
        raise ValueError(f"Nenhum diálogo válido encontrado em {path}.")
    return dialogues


class DialogueRetriever:
    def __init__(self, dialogues: list[Dialogue]):
        if not dialogues:
            raise ValueError("A busca precisa de pelo menos um diálogo.")

        self.dialogues = dialogues
        self.exact_matches: dict[str, str] = {}
        self.document_tokens = []
        document_frequency: dict[str, int] = {}

        for dialogue in dialogues:
            key = normalize_text(dialogue.question)
            self.exact_matches.setdefault(key, dialogue.answer)
            tokens = tokenize(dialogue.question)
            self.document_tokens.append(tokens)
            for token in tokens:
                document_frequency[token] = document_frequency.get(token, 0) + 1

        document_count = len(dialogues)
        self.idf = {
            token: math.log((document_count + 1) / (frequency + 1)) + 1
            for token, frequency in document_frequency.items()
        }

    def find_answer(self, question: str) -> str | None:
        normalized_question = normalize_text(question)
        exact_answer = self.exact_matches.get(normalized_question)
        if exact_answer is not None:
            return exact_answer

        query_tokens = tokenize(question)
        if not query_tokens:
            return None

        query_norm = math.sqrt(sum(self.idf.get(token, 1.0) ** 2 for token in query_tokens))
        best_score = 0.0
        best_answer = None

        for dialogue, candidate_tokens in zip(self.dialogues, self.document_tokens):
            overlap = query_tokens & candidate_tokens
            if not overlap:
                continue

            dot_product = sum(self.idf.get(token, 1.0) ** 2 for token in overlap)
            candidate_norm = math.sqrt(
                sum(self.idf.get(token, 1.0) ** 2 for token in candidate_tokens)
            )
            cosine = dot_product / (query_norm * candidate_norm)
            query_coverage = sum(self.idf.get(token, 1.0) for token in overlap) / sum(
                self.idf.get(token, 1.0) for token in query_tokens
            )
            score = 0.65 * cosine + 0.35 * query_coverage

            if score > best_score:
                best_score = score
                best_answer = dialogue.answer

        minimum_score = 0.68 if len(query_tokens) == 1 else 0.32
        return best_answer if best_score >= minimum_score else None
