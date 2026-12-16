"""Reconhecimento e respostas de piadas originais do Imperium."""

from dataclasses import dataclass
import random
import re

from .retrieval import normalize_text


@dataclass(frozen=True)
class Joke:
    setup: str
    punchline: str


JOKES = (
    Joke(
        "Por que o livro de matemática ficou triste?",
        "Porque estava cheio de problemas.",
    ),
    Joke(
        "O que o zero disse para o oito?",
        "Que cinto estiloso!",
    ),
    Joke(
        "Por que o computador foi ao médico?",
        "Porque estava com um vírus.",
    ),
    Joke(
        "Qual é o café mais perigoso?",
        "O ex-presso.",
    ),
    Joke(
        "O que a parede falou para a outra?",
        "A gente se encontra na esquina.",
    ),
    Joke(
        "Por que o celular foi para a escola?",
        "Para melhorar a conexão com a matéria.",
    ),
    Joke(
        "O que um lápis disse para o outro?",
        "Você está apontando para mim?",
    ),
    Joke(
        "Por que o calendário vivia ocupado?",
        "Porque os dias dele estavam contados.",
    ),
    Joke(
        "Qual é o animal mais antigo?",
        "A zebra, porque ainda é em preto e branco.",
    ),
    Joke(
        "O que o Wi-Fi disse quando perdeu o sinal?",
        "Acho que a nossa conexão esfriou.",
    ),
    Joke(
        "Por que o computador não foi à festa?",
        "Porque não tinha memória para guardar a data.",
    ),
    Joke(
        "O que a impressora falou para o papel?",
        "Essa relação está ficando cada vez mais impressa.",
    ),
    Joke(
        "Por que o tomate foi ao banco?",
        "Para tirar um extrato.",
    ),
    Joke(
        "Qual é o contrário de volátil?",
        "Vem cá, sobrinho.",
    ),
    Joke(
        "Por que o livro foi ao médico?",
        "Porque estava com as páginas em branco.",
    ),
    Joke(
        "O que a nuvem falou para o raio?",
        "Você me deixa eletrizada.",
    ),
    Joke(
        "Por que o fone de ouvido terminou o namoro?",
        "Porque precisava de um tempo para si.",
    ),
    Joke(
        "O que uma tecla disse para a outra?",
        "Você me aperta, mas eu continuo funcionando.",
    ),
    Joke(
        "Por que a mochila era boa em guardar segredo?",
        "Porque carregava tudo caladinha.",
    ),
    Joke(
        "Qual é o herói favorito do padeiro?",
        "O Pão-tástico.",
    ),
    Joke(
        "Por que o mapa foi promovido?",
        "Porque sempre sabia onde queria chegar.",
    ),
    Joke(
        "O que o jogador falou quando pausou a partida?",
        "Preciso salvar meu progresso... na vida real.",
    ),
    Joke(
        "Por que o teclado era organizado?",
        "Porque cada tecla ficava no seu lugar.",
    ),
    Joke(
        "O que a vírgula disse para a frase?",
        "Calma, ainda não terminei.",
    ),
    Joke(
        "Por que o elevador é bom em conversas?",
        "Porque sabe levar o papo para outro nível.",
    ),
)

JOKE_REQUESTS = (
    "conta uma piada",
    "me conta uma piada",
    "me conte uma piada",
    "me conta piada",
    "me conte piada",
    "conte uma piada",
    "fala uma piada",
    "faz uma piada",
    "me faz uma piada",
    "faca uma piada",
    "fazer uma piada",
    "faz piada",
    "faca piada",
    "manda uma piada",
    "manda piada",
    "conta piada",
    "quero uma piada",
    "uma piada",
    "piada",
    "me faz rir",
    "make a joke",
    "tell me a joke",
    "tell a joke",
    "make me laugh",
    "haz un chiste",
    "cuentame un chiste",
    "cuenta un chiste",
    "dime un chiste",
    "hazme reir",
)
JOKE_SETUP_PREFIXES = (
    "voce sabe o que",
    "voce sabe oq",
    "vc sabe o que",
    "vc sabe oq",
    "sabe o que",
    "sabe oq",
    "do you know what",
    "you know what",
    "sabes que",
    "sabes lo que",
)
JOKE_LAUGHTER_RESPONSES = (
    "Hahaha, boa 😄",
    "Kkkkk, essa foi boa 😄",
    "Boa! Essa me pegou 😄",
    "Hahaha, não esperava essa 😄",
    "Essa foi ótima 😄",
)
COMPLETED_SETUP_MARKERS = {
    "aconteceu", "e", "era", "es", "esta", "foi", "is", "significa",
    "sao",
}


def is_joke_request(question: str) -> bool:
    normalized = normalize_text(question)
    if normalized.startswith("plmds "):
        normalized = normalized[len("plmds "):]
    for polite_prefix in (
        "por favor ",
        "por gentileza ",
        "pelo amor de deus ",
        "pode ",
        "poderia ",
    ):
        if normalized.startswith(polite_prefix):
            normalized = normalized[len(polite_prefix):]
            break
    return any(
        normalized == expression
        or normalized.startswith(f"{expression} ")
        for expression in JOKE_REQUESTS
    )


def is_joke_setup(question: str) -> bool:
    normalized = normalize_text(question)
    matched_prefix = next(
        (
            prefix
            for prefix in sorted(JOKE_SETUP_PREFIXES, key=len, reverse=True)
            if normalized == prefix or normalized.startswith(f"{prefix} ")
        ),
        None,
    )
    if matched_prefix is None:
        return False

    raw_question = question.rstrip()
    if re.search(r"(?:\.{3}|…)\s*[!?]*$", raw_question):
        return True

    remainder = normalized.split()[len(matched_prefix.split()):]
    if not remainder:
        return True
    if COMPLETED_SETUP_MARKERS.intersection(remainder):
        return False
    return len(remainder) <= 2


def answer_joke_request(question: str) -> str | None:
    if not is_joke_request(question):
        return None
    joke = random.choice(JOKES)
    return f"{joke.setup}\n{joke.punchline}"


def joke_laughter_response() -> str:
    return random.choice(JOKE_LAUGHTER_RESPONSES)
