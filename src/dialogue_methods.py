"""Leitura segura das estratégias do banco de métodos conversacionais."""

from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import random
import re

if __package__:
    from .retrieval import normalize_text
else:
    from retrieval import normalize_text

ROOT = Path(__file__).resolve().parents[1]
METHODS_PATH = ROOT / "banco_metodos_linguisticos_pt_br.txt"
METHOD_RECORD_PATTERN = re.compile(
    r"(?ms)^ID: ([RE]\d{4})[ \t]*\r?\n(.*?)(?=^ID: [RE]\d{4}[ \t]*\r?$|\Z)"
)
REQUIRED_FIELDS = {
    "categoria",
    "nome",
    "objetivo",
    "contexto",
    "tom",
    "construcao",
    "exemplo",
}

PRAISE_STRATEGY_OPENERS = {
    "receber com naturalidade": "Valeu pelo elogio!",
    "valorizar os outros": "Obrigado, você também trouxe um papo legal!",
    "receber com leveza": "Valeu 😄",
    "devolver o carinho": "Obrigado pelo carinho!",
    "prolongar a conversa": "Valeu!",
    "responder com polidez": "Agradeço o elogio.",
    "evitar falsa modestia": "Obrigado! Fico feliz com esse feedback.",
    "mostrar emocao": "Poxa, valeu mesmo!",
    "receber com humor": "Valeu! Vou guardar no currículo de bot 😄",
    "celebrar coletivamente": "Obrigado! A conversa fica melhor com sua participação.",
}

PRAISE_FOLLOWUPS = (
    "O que mais você quer saber?",
    "Manda a próxima dúvida quando quiser.",
    "Bora continuar a conversa.",
    "Posso ajudar com mais alguma coisa?",
    "Pode contar comigo para a próxima.",
)

INSULT_STRATEGY_OPENERS = {
    "impor limite sem escalar": "Prefiro conversar sem ofensas.",
    "desarmar o ataque": "Entendi que você pode estar irritado.",
    "fazer o outro rever a fala": "Podemos discordar sem atacar.",
    "nao alimentar o conflito": "Vou deixar o xingamento de lado.",
    "mostrar o efeito da fala": "Esse tom dificulta a conversa.",
    "proteger se com clareza": "Não vou continuar com insultos.",
    "reduzir a tensao": "Parece que o papo esquentou.",
    "responder com elegancia": "Entendo que você não gostou.",
    "dar tempo ao outro": "Podemos retomar quando estiver mais tranquilo.",
    "manter a postura profissional": "Posso ajudar com a questão sem trocar insultos.",
}

INSULT_FOLLOWUPS = (
    "O que aconteceu?",
    "Qual ponto você quer resolver?",
    "Quer tentar explicar de outro jeito?",
    "Se for algo que eu errei, posso tentar corrigir.",
    "Pode me dizer como posso ajudar?",
)

COMPLIMENT_CATEGORY_REPLIES = {
    "inteligencia": (
        "Sua curiosidade e vontade de entender melhor as coisas são qualidades muito legais."
    ),
    "criatividade": (
        "Ter vontade de explorar ideias novas é uma qualidade criativa e valiosa."
    ),
    "personalidade": (
        "Seu jeito de participar da conversa já traz algo único para o papo."
    ),
    "gentileza": (
        "O cuidado em conversar com respeito é uma qualidade que faz diferença."
    ),
    "humor": (
        "Seu jeito descontraído ajuda a deixar a conversa mais leve."
    ),
    "esforco": (
        "O esforço que você coloca no que quer melhorar merece reconhecimento."
    ),
    "dedicacao": (
        "Sua dedicação para aprender e evoluir é uma qualidade muito bacana."
    ),
    "coragem": (
        "Ter iniciativa para perguntar e experimentar já é algo de que você pode se orgulhar."
    ),
    "responsabilidade": (
        "Querer entender as coisas com cuidado demonstra responsabilidade."
    ),
    "conhecimento": (
        "Sua curiosidade é um ótimo ponto de partida para aprender cada vez mais."
    ),
    "aparencia com respeito": (
        "Não consigo avaliar sua aparência por texto, mas sua atitude merece elogio: "
        "você está buscando aprender e evoluir."
    ),
    "conquistas": (
        "Cada passo que você dá para tirar uma ideia do papel merece ser reconhecido."
    ),
    "talentos": (
        "Sua iniciativa para experimentar ideias e transformá-las em algo concreto é uma força."
    ),
    "comunicacao": (
        "Explicar o que você quer com clareza ajuda muito a construir boas conversas."
    ),
    "maturidade": (
        "Parar para entender uma situação antes de agir é uma atitude madura."
    ),
    "generosidade": (
        "Compartilhar ideias e abrir espaço para outras pessoas é uma qualidade bonita."
    ),
    "persistencia": (
        "Continuar tentando, mesmo quando algo dá trabalho, mostra uma persistência admirável."
    ),
    "atitudes positivas": (
        "Sua disposição para aprender e melhorar já é uma qualidade que merece reconhecimento."
    ),
    "elogios engracados": (
        "Você merece um elogio: sua curiosidade tem mais energia que notificação de grupo 😄"
    ),
    "elogios discretos e espontaneos": (
        "Você tem uma curiosidade bem legal; é bom conversar com alguém que quer aprender."
    ),
}

class DialogueMethodLoadError(RuntimeError):
    """O banco de métodos não pôde ser lido ou validado."""


@dataclass(frozen=True)
class DialogueMethod:
    identifier: str
    category: str
    name: str
    objective: str
    context: str
    tone: str
    construction: str
    example: str


class DialogueMethodLibrary:
    def __init__(self, path: str | Path = METHODS_PATH) -> None:
        self.path = Path(path)
        try:
            text = self.path.read_text(encoding="utf-8-sig")
        except OSError as exc:
            raise DialogueMethodLoadError(
                f"Não foi possível ler o banco de métodos em {self.path}: {exc}"
            ) from exc
        except UnicodeError as exc:
            raise DialogueMethodLoadError(
                f"O banco de métodos não está em UTF-8: {self.path}"
            ) from exc

        self.methods = self._parse(text)
        if len(self.methods) != 4000:
            raise DialogueMethodLoadError(
                f"Esperadas 4000 fichas no banco; encontradas {len(self.methods)}."
            )
        identifiers = [method.identifier for method in self.methods]
        if len(set(identifiers)) != len(identifiers):
            raise DialogueMethodLoadError(
                "O banco contém identificadores de método duplicados."
            )
        expected_identifiers = {
            f"{prefix}{number:04d}"
            for prefix in ("R", "E")
            for number in range(1, 2001)
        }
        if set(identifiers) != expected_identifiers:
            raise DialogueMethodLoadError(
                "A sequência de identificadores do banco está incompleta ou inválida."
            )
        category_counts = Counter(
            normalize_text(method.category) for method in self.methods
        )
        if len(category_counts) != 40 or set(category_counts.values()) != {100}:
            raise DialogueMethodLoadError(
                "O banco deve conter 40 categorias com 100 fichas em cada uma."
            )

        response_methods = self.methods_for("Respostas a elogios", "R")
        insult_methods = self.methods_for("Respostas a insultos", "R")
        compliment_methods = self.methods_for("Atitudes positivas", "E")
        self._validate_strategies(
            response_methods,
            set(PRAISE_STRATEGY_OPENERS),
            "respostas a elogios",
        )
        self._validate_strategies(
            insult_methods,
            set(INSULT_STRATEGY_OPENERS),
            "respostas a insultos",
        )
        if not compliment_methods:
            raise DialogueMethodLoadError(
                "O banco não contém métodos da categoria de elogios positiva."
            )

    @staticmethod
    def _parse(text: str) -> list[DialogueMethod]:
        methods = []
        for match in METHOD_RECORD_PATTERN.finditer(text):
            identifier, body = match.groups()
            fields = {}
            for line in body.splitlines():
                if line.startswith("------") or line.startswith("PARTE "):
                    break
                field_name, separator, value = line.partition(": ")
                if separator:
                    key = normalize_text(field_name)
                    fields.setdefault(key, value.strip())

            missing = REQUIRED_FIELDS.difference(fields)
            if missing:
                raise DialogueMethodLoadError(
                    f"A ficha {identifier} não contém os campos: "
                    f"{', '.join(sorted(missing))}."
                )
            methods.append(
                DialogueMethod(
                    identifier=identifier,
                    category=fields["categoria"],
                    name=fields["nome"],
                    objective=fields["objetivo"],
                    context=fields["contexto"],
                    tone=fields["tom"],
                    construction=fields["construcao"],
                    example=fields["exemplo"],
                )
            )

        if not methods:
            raise DialogueMethodLoadError(
                "O arquivo não contém fichas de métodos reconhecíveis."
            )
        return methods

    @staticmethod
    def _validate_strategies(
        methods: list[DialogueMethod],
        expected: set[str],
        label: str,
    ) -> None:
        strategies = {normalize_text(method.objective) for method in methods}
        if not methods or strategies != expected:
            raise DialogueMethodLoadError(
                f"As estratégias da categoria {label} não correspondem "
                "ao formato esperado."
            )

    def methods_for(
        self,
        category: str,
        identifier_prefix: str | None = None,
    ) -> list[DialogueMethod]:
        normalized_category = normalize_text(category)
        return [
            method
            for method in self.methods
            if normalize_text(method.category) == normalized_category
            and (
                identifier_prefix is None
                or method.identifier.startswith(identifier_prefix)
            )
        ]

    @staticmethod
    def _pick_strategy(
        methods: list[DialogueMethod],
        strategies: dict[str, str],
    ) -> str:
        method = random.choice(methods)
        strategy = normalize_text(method.objective)
        try:
            return strategies[strategy]
        except KeyError as exc:
            raise DialogueMethodLoadError(
                f"Estratégia sem resposta segura cadastrada: {method.objective}"
            ) from exc

    def respond_to_praise(self) -> str:
        opener = self._pick_strategy(
            self.methods_for("Respostas a elogios", "R"),
            PRAISE_STRATEGY_OPENERS,
        )
        return f"{opener} {random.choice(PRAISE_FOLLOWUPS)}"

    def respond_to_insult(self) -> str:
        opener = self._pick_strategy(
            self.methods_for("Respostas a insultos", "R"),
            INSULT_STRATEGY_OPENERS,
        )
        followup = random.choice(INSULT_FOLLOWUPS)
        return f"Não gosto de xingamentos. {opener} {followup}"

    def compliment_user(self, question: str) -> str:
        normalized_question = normalize_text(question)
        selected_category = "Atitudes positivas"
        category_terms = (
            ("Inteligência", ("inteligencia", "inteligente", "raciocinio")),
            ("Criatividade", ("criatividade", "criativo", "criativa")),
            ("Gentileza", ("gentileza", "gentil", "educado", "educada")),
            ("Humor", ("humor", "engracado", "engracada")),
            ("Esforço", ("esforco", "esforcado", "esforcada")),
            ("Dedicação", ("dedicacao", "dedicado", "dedicada")),
            ("Coragem", ("coragem", "corajoso", "corajosa")),
            ("Responsabilidade", ("responsabilidade", "responsavel")),
            ("Conhecimento", ("conhecimento", "sabedoria")),
            (
                "Aparência (com respeito)",
                ("aparencia", "bonito", "bonita", "beleza"),
            ),
            ("Conquistas", ("conquista", "conquistas", "realizacao")),
            ("Talentos", ("talento", "talentoso", "talentosa")),
            ("Comunicação", ("comunicacao", "comunicativo", "comunicativa")),
            ("Maturidade", ("maturidade", "maduro", "madura")),
            ("Generosidade", ("generoso", "generosa", "generosidade")),
            ("Persistência", ("persistencia", "persistente")),
        )
        for category, terms in category_terms:
            if any(term in normalized_question.split() for term in terms):
                selected_category = category
                break

        category_methods = self.methods_for(selected_category, "E")
        if not category_methods:
            raise DialogueMethodLoadError(
                f"O banco não contém a categoria de elogio {selected_category}."
            )
        method = random.choice(category_methods)
        return COMPLIMENT_CATEGORY_REPLIES[normalize_text(method.category)]


@lru_cache(maxsize=1)
def get_dialogue_method_library() -> DialogueMethodLibrary:
    return DialogueMethodLibrary()
