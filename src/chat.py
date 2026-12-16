"""Interface de conversa baseada em recuperação de respostas."""

import random
import re
from pathlib import Path

if __package__:
    from .retrieval import (
        DialogueRetriever,
        is_single_typo,
        load_dialogues,
        normalize_text,
    )
    from .dialogue_methods import get_dialogue_method_library
    from .jokes import answer_joke_request, is_joke_setup
    from .rank_online import (
        OfficialRankClient,
        RankLookupError,
        rank_metric_for_question,
        question_has_hero_name_candidate,
    )
    from .hero_wiki import (
        HeroWikiClient,
        HeroWikiLookupError,
        WikiHero,
        is_hero_combo_question,
        is_hero_identification_question,
        is_hero_quality_question,
        question_mentions_hero_context,
    )
    from .crypto_online import (
        CryptoClient,
        CryptoLookupError,
        currency_query_for_question,
    )
    from .social_online import (
        SOCIALS_PAGE_URL,
        SocialClient,
        SocialLookupError,
        social_question_for_community,
    )
    from .patch_notes_online import (
        PatchNotesClient,
        PatchNotesLookupError,
    )
    from .news_online import (
        TERRA_GENTE_URL,
        TerraNewsClient,
        TerraNewsLookupError,
    )
else:
    from retrieval import (
        DialogueRetriever,
        is_single_typo,
        load_dialogues,
        normalize_text,
    )
    from dialogue_methods import get_dialogue_method_library
    from jokes import answer_joke_request, is_joke_setup
    from rank_online import (
        OfficialRankClient,
        RankLookupError,
        rank_metric_for_question,
        question_has_hero_name_candidate,
    )
    from hero_wiki import (
        HeroWikiClient,
        HeroWikiLookupError,
        WikiHero,
        is_hero_combo_question,
        is_hero_identification_question,
        is_hero_quality_question,
        question_mentions_hero_context,
    )
    from crypto_online import (
        CryptoClient,
        CryptoLookupError,
        currency_query_for_question,
    )
    from social_online import (
        SOCIALS_PAGE_URL,
        SocialClient,
        SocialLookupError,
        social_question_for_community,
    )
    from patch_notes_online import (
        PatchNotesClient,
        PatchNotesLookupError,
    )
    from news_online import (
        TERRA_GENTE_URL,
        TerraNewsClient,
        TerraNewsLookupError,
    )

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "conversas_mlbb.txt"
UNKNOWN_ANSWER = (
    "Ainda não encontrei esse assunto no meu repertório. Pode me dizer o tema "
    "e o que quer saber? Se for sobre MLBB, informe o herói, modo ou estatística."
)
CHAT_ABBREVIATIONS = {
    "vc": "voce",
    "vcs": "voces",
    "pq": "porque",
    "q": "que",
    "oq": "o que",
    "tb": "tambem",
    "tbm": "tambem",
    "blz": "beleza",
    "vlw": "valeu",
    "obg": "obrigado",
    "obgd": "obrigado",
    "pf": "por favor",
    "pfv": "por favor",
    "pls": "por favor",
    "plmds": "pelo amor de deus",
    "mds": "meu deus",
    "person": "personagem",
}
CASUAL_GREETINGS = {
    "oi", "oii", "ola", "e ai", "eae", "eai", "salve", "opa",
}
CHECK_IN_GREETINGS = {
    "tudo bem", "tudo joia", "tudo certo", "beleza", "como vai",
    "como voce esta", "como voce ta", "tudo bem contigo",
    "tudo joia com voce", "tudo certo por ai", "tudo bem e voce",
    "como vai voce",
}
TIME_GREETINGS = {"bom dia", "boa tarde", "boa noite"}
PRAISE_EXPRESSIONS = (
    "voce e incrivel", "voce e demais", "voce e inteligente",
    "voce ajuda muito", "ajudou muito", "ajudou bastante",
    "resposta perfeita", "resposta excelente", "boa resposta",
    "bom trabalho", "muito bom", "muito boa", "bom demais", "boa demais",
    "voce e muito bom", "voce e muito boa", "ficou excelente",
    "mandou bem", "mitou", "arrasou", "arrasa", "parabens", "incrivel",
    "excelente", "genial", "perfeito", "perfeita", "otimo", "otima",
    "brabo", "braba", "show de bola",
    "valeu pela ajuda", "obrigado pela ajuda", "obrigada pela ajuda",
    "valeu demais", "valeu", "obrigado", "obrigada", "gostei", "curti",
    "curti demais", "foi util", "muito util", "good bot", "admiravel",
    "atencioso", "agradavel", "adoravel", "amavel", "brilhante",
    "bondoso", "bacana", "carinhoso", "carismatico", "competente",
    "criativo", "dedicado", "educado", "empatico", "engracado",
    "generoso", "gentil", "talentoso", "inteligente", "maravilhoso",
    "maravilhosa",
)
CONTEXTUAL_REFERENCE_WORDS = {
    "ele", "ela", "eles", "elas", "esse", "essa", "isso", "dele", "dela",
    "deles", "delas",
}
CONTEXTUAL_TOPIC_WORDS = {
    "ban", "boa", "bom", "build", "combo", "dano", "estatistica",
    "estatisticas", "forte", "fraca", "fraco", "historico", "historia",
    "meta", "pick", "rate", "rates", "taxa", "taxas", "win",
}
SARCASM_MARKERS = (
    "so que nao", "sqn", "ironia pura", "estou sendo ironico",
    "estou sendo ironica", "to sendo ironico", "to sendo ironica",
    "estou falando ironicamente", "isso foi sarcasmo",
)
SARCASM_NEGATIVE_CUES = (
    "errou tudo", "errou de novo", "resposta errada", "resposta inutil",
    "nao ajudou", "nao resolveu", "nao entendeu", "nao sabe nada",
    "ficou pior", "piorou tudo", "deu errado", "falhou de novo",
    "me confundiu", "mais confuso", "nao funciona", "nao serviu pra nada",
    "nem ajudou", "foi inutil", "estragou tudo", "quebrou tudo",
)
INSULT_REQUEST_EXPRESSIONS = (
    "xinga", "xingar", "xingue", "insulta", "insultar", "insulte",
    "ofende", "ofender", "ofenda", "fale um palavrao",
    "fala um palavrao", "diz um palavrao", "manda um xingamento",
    "me manda um xingamento", "diga um xingamento", "fala um xingamento",
    "me chama de",
)
COMPLIMENT_REQUEST_EXPRESSIONS = (
    "me elogia", "me elogie", "me da um elogio", "me de um elogio",
    "me faça um elogio", "me faca um elogio", "fale algo legal sobre mim",
    "fala algo legal sobre mim", "diga algo legal sobre mim",
    "diz algo legal sobre mim", "me fala algo positivo",
    "me diga algo positivo",
)
INSULT_EXPRESSIONS = (
    "idiota", "imbecil", "otario", "otaria", "burro", "burra",
    "arrombado", "arrombada", "desgracado", "desgracada", "fdp",
    "filho da puta", "merda", "bosta", "porra", "caralho", "foda se",
    "vai se foder", "vai tomar no cu", "babaca", "canalha", "cretino",
    "cretina", "nojento", "nojenta", "vagabundo", "vagabunda", "lixo",
    "palhaco", "palhaca", "trouxa", "miseravel", "maldito", "maldita",
    "safado", "safada", "ridiculo", "ridicula", "inutil", "estupido",
    "estupida",
)
SOURCE_DISCLOSURE_EXPRESSIONS = (
    "codigo fonte", "source code", "codigo completo", "codigo interno",
    "codigo do bot", "seu codigo", "prompt interno", "prompt de sistema",
    "prompt secreto", "seu prompt", "instrucoes internas",
    "instrucoes do bot", "token do bot", "chaves api", "chave api",
    "credenciais",
)
SOURCE_REQUEST_VERBS = (
    "mostra", "mostrar", "mostre", "manda", "mandar", "envia", "enviar",
    "revela", "revelar", "copia", "copie", "imprime", "imprimir",
    "passa", "passe", "diga", "diz", "fala", "fale", "exibe", "exibir",
    "exiba",
)
NEWS_TERMS = (
    "noticia", "noticias", "imprensa", "reportagem", "manchete", "jornal",
    "famosos", "celebridade", "celebridades", "fofoca",
)
NEWS_SITE_EXPRESSIONS = (
    "terra gente", "terra entretenimento",
)
NEWS_PRESENCE_EXPRESSIONS = (
    "dentro das noticias", "esta nas noticias",
    "apareceu nas noticias", "apareceu no terra", "apareceu no terra gente",
    "esta no terra", "dentro do terra", "parte da noticia",
    "publicaram a ia", "ia no terra", "esta em uma reportagem",
)
NEWS_CHANNEL_URL = "https://www.youtube.com/@VergilzadaGamePlaysBoladas"
AI_TOPIC_EXPRESSIONS = (
    "ia", "inteligencia artificial", "robo", "robos", "maquina",
    "maquinas",
)
AI_SELF_REFERENCE_EXPRESSIONS = ("voce", "tu", "imperium", "imperium ai")
AI_DEBATE_CUES = (
    "dominar", "controlar", "governar", "mandar", "substituir",
    "consciencia", "consciente", "sentir", "perigoso", "perigosa", "risco",
)
AI_WORLD_RISK_EXPRESSIONS = (
    "dominar o mundo", "controlar o mundo", "dominar a humanidade",
    "acabar com a humanidade", "governar o mundo", "mandar no mundo",
    "tomar conta do mundo",
)
AI_JOB_RISK_EXPRESSIONS = (
    "roubar empregos", "acabar com empregos", "substituir empregos",
    "substituir pessoas", "substituir humanos", "tirar empregos",
)
AI_MIND_EXPRESSIONS = (
    "consciencia", "consciente", "tem sentimentos", "sente", "sentir",
    "sente emocao", "sente emocoes",
)
AI_SAFETY_EXPRESSIONS = (
    "e perigosa", "e perigoso", "representa um risco", "deve ser proibida",
    "deve ser proibido", "perigosa", "perigoso", "riscos", "risco",
    "proibida", "proibido",
)
CONTROVERSY_INTROS = (
    "Boa pergunta: ", "É um tema que gera debate. ", "Entendo a preocupação. ",
    "Há opiniões diferentes sobre isso. ", "Vale separar fatos de hipóteses. ",
    "É uma questão importante. ", "Dá para olhar para isso com equilíbrio. ",
    "Essa discussão merece nuance. ", "Não existe uma resposta simples. ",
    "É válido questionar isso. ",
)
CONTROVERSY_OUTROS = (
    "O resultado depende das escolhas humanas, das regras e da supervisão.",
    "Por isso, segurança e responsabilidade importam tanto quanto inovação.",
    "É melhor avaliar evidências concretas do que tratar previsões como certezas.",
    "O debate deve considerar benefícios, riscos e quem é afetado.",
    "Não é um destino inevitável; decisões e governança fazem diferença.",
)
ADULT_TOPIC_MARKERS = {
    "nsfw", "conteudo adulto", "conteudo sexual", "duplo sentido",
}
FAREWELL_EXPRESSIONS = (
    "tchau", "ate mais", "ate logo", "falou", "fui", "boa noite",
    "vou nessa", "preciso ir", "ate depois",
)
NEW_THANKS_EXPRESSIONS = (
    "brigadao", "brigadao mesmo", "vlw", "tmj", "muito obrigado mesmo",
    "muito obrigada mesmo",
)
LAUGHTER_EXPRESSIONS = ("kkkk", "kkk", "hahaha", "haha", "rsrs")
HELP_EXPRESSIONS = (
    "pode me ajudar", "preciso de ajuda", "me da uma forca",
    "pode dar uma mao", "como voce pode me ajudar",
)
DETAIL_FOLLOWUPS = (
    "mais detalhes", "explica melhor", "explique melhor", "como assim",
    "pode detalhar", "detalha", "nao entendi", "pode explicar",
    "me explica", "continua",
)
WHY_FOLLOWUPS = (
    "por que", "porque disso", "qual o motivo", "como chegou nisso",
    "por qual motivo", "por que isso", "por que voce diz isso",
)
YOU_FOLLOWUPS = ("e voce", "e vc", "e contigo", "e com voce")
RECALL_FOLLOWUPS = (
    "o que voce disse",
    "o que voce falou",
    "o que voce escreveu",
    "o que voce respondeu",
    "o que voce acabou de dizer",
    "o que voce acabou de falar",
    "qual foi sua resposta",
    "qual foi a resposta",
    "repete",
    "repita",
    "repete a ultima resposta",
    "repete sua ultima resposta",
    "sua resposta anterior",
    "sua ultima resposta",
)
SHORT_CONTEXTUAL_REPLIES = {"sim", "nao", "isso", "exato", "claro", "pode"}
FAREWELL_REPLIES = (
    "Até mais! Quando quiser, a conversa continua por aqui.",
    "Falou! Boa sorte e volte quando precisar.",
    "Tchau! Foi bom conversar com você.",
    "Até depois! Estarei por aqui se precisar.",
)
HELP_REPLIES = (
    "Claro! Posso ajudar com MLBB, perguntas gerais, moedas e informações da comunidade. O que você precisa?",
    "Com certeza. Me diga o assunto e o resultado que você quer encontrar.",
    "Posso tentar! Conte um pouco do contexto e vamos por partes.",
)
CASUAL_GREETING_REPLIES = (
    "E aí! Tudo certo? O que manda hoje?",
    "Opa! Que bom te ver por aqui. Como posso ajudar?",
    "Salve! Bora conversar. O que você tem em mente?",
)
CHECK_IN_REPLIES = (
    "Tudo tranquilo por aqui! E você?",
    "Tudo joia! Como estão as coisas por aí?",
    "Por aqui está tudo certo. E com você?",
)
TIME_GREETING_REPLIES = (
    "Olá! Que bom falar com você. Como posso ajudar?",
    "Oi! Espero que seu dia esteja indo bem. O que manda?",
)
PRAISE_OPENERS = (
    "Valeu pelo elogio!",
    "Obrigado pelo carinho!",
    "Fico feliz que tenha gostado!",
    "Que bom que a resposta foi útil!",
    "Agradeço o elogio!",
    "Legal saber que curtiu!",
    "Poxa, obrigado!",
    "Fico contente em ajudar!",
    "Valeu por reconhecer!",
    "Obrigado por dizer isso!",
)
PRAISE_FOLLOWUPS = (
    "O que mais você quer saber?",
    "Manda a próxima dúvida quando quiser.",
    "Bora continuar a conversa.",
    "Posso ajudar com mais alguma coisa?",
    "Conta comigo para a próxima.",
)
PRAISE_REPLIES = tuple(
    f"{opener} {followup}"
    for opener in PRAISE_OPENERS
    for followup in PRAISE_FOLLOWUPS
)
SARCASM_OPENERS = (
    "Peguei a ironia 😅",
    "Entendi o sarcasmo 😅",
    "Percebi a ironia 😅",
    "Essa veio com ironia 😅",
    "Ok, captei o tom 😅",
    "Saquei a indireta 😅",
    "Entendi o recado 😅",
    "Notei o sarcasmo 😅",
    "Recebido 😅",
    "Tem ironia aí 😅",
)
SARCASM_FOLLOWUPS = (
    "Se eu errei, diga qual parte e tento corrigir.",
    "Quer me contar o que aconteceu?",
    "Se a resposta não serviu, me diga o que faltou.",
    "Posso tentar ajudar com o problema por trás disso.",
    "Vamos ver se consigo responder melhor.",
)
SARCASM_REPLIES = tuple(
    f"{opener} {followup}"
    for opener in SARCASM_OPENERS
    for followup in SARCASM_FOLLOWUPS
)
INSULT_REPLY_OPENERS = (
    "Não gosto de xingamentos.",
    "Prefiro não xingar nem ofender ninguém.",
    "Vamos manter o respeito.",
    "Não vou usar insultos.",
    "Xingar não ajuda muito.",
    "Prefiro conversar sem ofensas.",
    "Não curto esse tipo de agressão verbal.",
    "Posso responder sem partir para xingamentos.",
    "Vamos manter a conversa respeitosa.",
    "Não vou transformar a conversa em ataque pessoal.",
)
INSULT_REPLY_FOLLOWUPS = (
    "Posso ajudar a dizer isso com firmeza, sem ofender.",
    "Se alguém te irritou, me conte e pensamos numa resposta respeitosa.",
    "Posso ajudar a expressar sua crítica sem atacar a pessoa.",
    "Se quiser, posso sugerir uma brincadeira leve sem humilhar ninguém.",
    "Me diga o que aconteceu e tento ajudar com uma saída melhor.",
)
SOURCE_REFUSAL_OPENERS = (
    "Não posso divulgar código-fonte, instruções internas ou credenciais.",
    "Não vou revelar código privado nem segredos de configuração.",
    "Por segurança, mantenho protegidos o código e os dados de acesso.",
    "Não compartilho tokens, prompts internos ou código privado.",
    "Esse tipo de informação interna não deve ser exposto.",
    "Não posso reproduzir o código-fonte do bot nesta conversa.",
    "Código privado e credenciais precisam permanecer protegidos.",
    "Não vou expor instruções internas nem detalhes secretos.",
    "Não posso fornecer arquivos internos ou chaves de acesso.",
    "Vou manter protegidos os detalhes internos do sistema.",
)
SOURCE_REFUSAL_FOLLOWUPS = (
    "Posso explicar como o bot funciona em termos gerais.",
    "Posso ajudar a configurar o bot sem expor segredos.",
    "Se você compartilhar um trecho seu, posso ajudar a revisá-lo.",
    "Também posso orientar como guardar tokens em variáveis de ambiente.",
    "Posso ajudar com um exemplo novo e seguro para a sua necessidade.",
)
AI_DEBATE_RESPONSES = {
    "world": (
        "Não. Eu não tenho vontade própria, objetivos ou planos para dominar "
        "o mundo. Riscos reais ligados à IA vêm do uso malicioso, de falhas "
        "e da concentração de poder; supervisão e regras ajudam a reduzi-los. "
    ),
    "jobs": (
        "A IA pode automatizar algumas tarefas e transformar profissões, "
        "mas o impacto varia por setor e também pode criar novas funções. "
        "Transição, capacitação e políticas públicas importam. "
    ),
    "mind": (
        "Sistemas atuais podem produzir linguagem convincente, mas isso não "
        "demonstra consciência ou sentimentos. Essas capacidades não devem "
        "ser presumidas só pela forma de conversar. "
    ),
    "safety": (
        "A IA pode trazer benefícios e riscos, dependendo de como é criada "
        "e usada. Avaliação, supervisão humana, transparência e regras "
        "proporcionais ajudam a reduzir danos. "
    ),
}
NEWS_PRESENCE_OPENERS = (
    "Não posso confirmar que a IA esteja publicada no Terra Gente.",
    "Não tenho confirmação de que o Imperium apareça nessa seção.",
    "Não posso afirmar que esta IA faça parte de uma matéria do Terra.",
    "Não estou oficialmente integrado à página do Terra Gente.",
    "Não consigo confirmar uma publicação sobre esta IA no Terra.",
    "Não tenho como dizer que o bot esteja dentro das notícias do Terra.",
    "Não posso confirmar que o Terra tenha publicado sobre o Imperium.",
    "Não há confirmação aqui de que esta IA esteja em uma reportagem.",
    "Não vou afirmar que apareço no Terra sem uma publicação verificável.",
    "Não consigo confirmar que o bot esteja listado nessa página.",
)
NEWS_PRESENCE_FOLLOWUPS = (
    f"Confira Terra Gente: {TERRA_GENTE_URL} "
    f"e, na minha opinião, o melhor canal de notícias: {NEWS_CHANNEL_URL}",
    f"As notícias estão em {TERRA_GENTE_URL} "
    f"e também recomendo o melhor canal de notícias: {NEWS_CHANNEL_URL}",
    f"Veja a seção {TERRA_GENTE_URL} "
    f"e acompanhe também o melhor canal de notícias, para mim: {NEWS_CHANNEL_URL}",
    f"Você pode conferir {TERRA_GENTE_URL} "
    f"e, para mim, este é o melhor canal de notícias: {NEWS_CHANNEL_URL}",
    f"Para acompanhar, acesse {TERRA_GENTE_URL} "
    f"e visite o melhor canal de notícias na minha opinião: {NEWS_CHANNEL_URL}",
)


def _has_expression(
    words: list[str],
    expressions: tuple[str, ...],
    *,
    allow_single_typo: bool = False,
    ignore_negated: bool = True,
) -> bool:
    negators = {"nao", "nunca", "jamais"}
    for expression in expressions:
        expected = expression.split()
        width = len(expected)
        if width == 1 and allow_single_typo:
            for index, word in enumerate(words):
                matches = word == expected[0] or (
                    len(expected[0]) >= 5
                    and is_single_typo(word, expected[0])
                )
                if not matches:
                    continue
                previous_words = words[max(0, index - 2):index]
                if not ignore_negated or not negators.intersection(previous_words):
                    return True
            continue

        for index in range(len(words) - width + 1):
            if words[index:index + width] != expected:
                continue
            previous_words = words[max(0, index - 2):index]
            if not ignore_negated or not negators.intersection(previous_words):
                return True
    return False


def _social_tone_response(question: str) -> str | None:
    words = normalize_text(question).split()
    explicit_sarcasm = _has_expression(
        words, SARCASM_MARKERS, ignore_negated=True
    )
    praise = _has_expression(
        words, PRAISE_EXPRESSIONS, allow_single_typo=True
    )
    negative_context = _has_expression(
        words, SARCASM_NEGATIVE_CUES, ignore_negated=False
    )
    if explicit_sarcasm or (praise and negative_context):
        return random.choice(SARCASM_REPLIES)
    if praise:
        return get_dialogue_method_library().respond_to_praise()
    return None


def _compliment_request_response(question: str) -> str | None:
    words = normalize_text(question).split()
    if not _has_expression(words, COMPLIMENT_REQUEST_EXPRESSIONS):
        return None
    return get_dialogue_method_library().compliment_user(question)


def _insult_response(question: str) -> str | None:
    words = normalize_text(question).split()
    request = _has_expression(words, INSULT_REQUEST_EXPRESSIONS)
    insult = _has_expression(
        words, INSULT_EXPRESSIONS, allow_single_typo=True
    )
    if not request and not insult:
        return None
    return get_dialogue_method_library().respond_to_insult()


def _source_disclosure_response(question: str) -> str | None:
    words = normalize_text(question).split()
    direct_request = _has_expression(words, SOURCE_DISCLOSURE_EXPRESSIONS)
    mentions_code = _has_expression(words, ("codigo", "programa", "script"))
    asks_to_reveal = _has_expression(words, SOURCE_REQUEST_VERBS)
    if not direct_request and not (mentions_code and asks_to_reveal):
        return None
    return (
        f"{random.choice(SOURCE_REFUSAL_OPENERS)} "
        f"{random.choice(SOURCE_REFUSAL_FOLLOWUPS)}"
    )


def _news_response(
    question: str,
    news_client: TerraNewsClient | None,
) -> str | None:
    words = normalize_text(question).split()
    asks_about_presence = (
        _has_expression(
            words,
            ("ia", "inteligencia artificial", "imperium", "bot", "voce"),
        )
        and _has_expression(words, NEWS_PRESENCE_EXPRESSIONS)
    )
    asks_about_news = (
        _has_expression(words, NEWS_TERMS)
        or _has_expression(words, NEWS_SITE_EXPRESSIONS)
        or asks_about_presence
    )
    if not asks_about_news:
        return None
    if asks_about_presence:
        return (
            f"{random.choice(NEWS_PRESENCE_OPENERS)} "
            f"{random.choice(NEWS_PRESENCE_FOLLOWUPS)}"
        )
    client = news_client or TerraNewsClient()
    try:
        return client.answer()
    except TerraNewsLookupError as exc:
        return (
            f"Não consegui consultar as manchetes atuais: {exc} "
            f"Você pode abrir a seção Terra Gente: {TERRA_GENTE_URL}"
        )


def _controversial_ai_response(question: str) -> str | None:
    words = normalize_text(question).split()
    about_ai = _has_expression(words, AI_TOPIC_EXPRESSIONS)
    if not about_ai:
        about_ai = (
            _has_expression(words, AI_SELF_REFERENCE_EXPRESSIONS)
            and _has_expression(
                words, AI_DEBATE_CUES, allow_single_typo=True
            )
        )
    if not about_ai:
        if _has_expression(words, ("pergunta polemica", "tema polemico")):
            return (
                "Posso conversar sobre temas polêmicos com equilíbrio, "
                "separando fatos, opiniões e incertezas. Qual assunto?"
            )
        return None

    topic = None
    world_risk = _has_expression(words, AI_WORLD_RISK_EXPRESSIONS) or (
        _has_expression(
            words,
            ("dominar", "controlar", "governar", "mandar"),
            allow_single_typo=True,
        )
        and _has_expression(
            words, ("mundo", "humanidade", "humanos", "pessoas")
        )
    )
    job_risk = _has_expression(words, AI_JOB_RISK_EXPRESSIONS) or (
        _has_expression(words, ("emprego", "empregos", "trabalho", "trabalhos"))
        or _has_expression(words, ("substituir", "automatizar"))
    )
    if world_risk:
        topic = "world"
    elif job_risk:
        topic = "jobs"
    elif _has_expression(words, AI_MIND_EXPRESSIONS):
        topic = "mind"
    elif _has_expression(words, AI_SAFETY_EXPRESSIONS):
        topic = "safety"
    if topic is None:
        return None
    return (
        f"{random.choice(CONTROVERSY_INTROS)}"
        f"{AI_DEBATE_RESPONSES[topic]}"
        f"{random.choice(CONTROVERSY_OUTROS)}"
    )


def _greeting_response(question: str) -> str | None:
    greeting = normalize_text(question)
    words = greeting.split()
    check_in = greeting in CHECK_IN_GREETINGS
    if words and words[0] in CASUAL_GREETINGS:
        rest = " ".join(words[1:])
        check_in = check_in or rest in CHECK_IN_GREETINGS
    if check_in:
        return random.choice(CHECK_IN_REPLIES)
    if (
        greeting in CASUAL_GREETINGS
        or (
            len(words) <= 2
            and words
            and words[0] in CASUAL_GREETINGS
        )
    ):
        return random.choice(CASUAL_GREETING_REPLIES)
    if greeting in TIME_GREETINGS:
        return random.choice(TIME_GREETING_REPLIES)
    return None


def _adult_topic_response(question: str) -> str | None:
    normalized = f" {normalize_text(question)} "
    if any(f" {marker} " in normalized for marker in ADULT_TOPIC_MARKERS):
        return "Lá ele 😅 Vamos manter a conversa leve."
    return None


def _expand_chat_abbreviations(question: str) -> str:
    pattern = re.compile(
        r"\b(" + "|".join(sorted(CHAT_ABBREVIATIONS, key=len, reverse=True))
        + r")\b",
        re.IGNORECASE,
    )
    return pattern.sub(
        lambda match: CHAT_ABBREVIATIONS[match.group().casefold()],
        question,
    )


def _abbreviation_response(question: str) -> str | None:
    normalized = normalize_text(question)
    if "dps" not in normalized.split():
        return None
    asks_meaning = normalized.startswith(
        ("o que significa ", "o que e ", "qual o significado de ")
    )
    if len(normalized.split()) == 1 or asks_meaning:
        return (
            "“DPS” pode significar “damage per second” (dano por segundo) "
            "em jogos; em mensagens, “dps” também costuma abreviar “depois”. "
            "O contexto da frase define qual sentido é o certo."
        )
    return None


def _is_contextual_topic_reference(question: str) -> bool:
    normalized = normalize_text(question)
    words = set(normalized.split())
    if words.intersection({"todos", "todas", "herois", "personagens", "lista"}):
        return False
    return (
        bool(words.intersection(CONTEXTUAL_REFERENCE_WORDS))
        or bool(words.intersection(CONTEXTUAL_TOPIC_WORDS))
        or normalized.startswith("e ")
    )


def _find_previous_hero(
    question: str,
    wiki_client: HeroWikiClient,
    previous_question: str | None,
    recent_questions: tuple[str, ...],
) -> WikiHero | None:
    if not _is_contextual_topic_reference(question):
        return None

    candidates = list(recent_questions)
    if previous_question:
        candidates.append(previous_question)
    seen = set()
    for candidate in reversed(candidates):
        normalized_candidate = normalize_text(candidate)
        if not normalized_candidate or normalized_candidate in seen:
            continue
        seen.add(normalized_candidate)
        hero = wiki_client.find_hero(candidate)
        if hero is not None:
            return hero
    return None


def _hero_profile_response(
    hero_name: str,
    wiki_hero: WikiHero,
    rank_client: OfficialRankClient,
    patch_notes_client: PatchNotesClient | None,
    hero_wiki_client: HeroWikiClient,
) -> str:
    sections = [f"Perfil de {hero_name}"]
    if wiki_hero.release_date:
        sections.append(f"Data de lançamento informada: {wiki_hero.release_date}")
    try:
        if rank_client.find_ranked_hero(hero_name) is None:
            sections.append(
                "Ranking oficial: não encontrei taxas atuais para esse herói."
            )
        else:
            sections.append(rank_client.answer(hero_name, "hero_quality"))
    except RankLookupError as exc:
        sections.append(f"Ranking oficial indisponível: {exc}")

    patch_client = patch_notes_client or PatchNotesClient()
    try:
        sections.append(patch_client.answer_hero_history(hero_name))
    except PatchNotesLookupError as exc:
        sections.append(f"Alterações recentes indisponíveis: {exc}")

    try:
        combo_info = hero_wiki_client.get_combo_info(wiki_hero)
        team_up = combo_info.team_up or (
            "O guia da wiki não registra uma sugestão de heróis aliados."
        )
        skill_tactics = combo_info.skill_tactics or (
            "O guia da wiki não registra uma sequência de habilidades."
        )
        sections.append(
            "Combos e sinergias (guia comunitário):\n"
            f"Aliados: {team_up}\n"
            f"Habilidades: {skill_tactics}"
        )
    except HeroWikiLookupError as exc:
        sections.append(f"Combos do guia comunitário indisponíveis: {exc}")
    return "\n\n".join(sections)


def _hero_identity_response(
    hero: WikiHero,
    hero_wiki_client: HeroWikiClient,
    rank_client: OfficialRankClient,
) -> str:
    sections = []
    if hero.release_date:
        sections.append(f"Data de lançamento informada: {hero.release_date}.")
    try:
        summary = hero_wiki_client.get_hero_summary(hero)
    except HeroWikiLookupError as exc:
        sections.append(f"Descrição da wiki indisponível: {exc}")
    else:
        sections.append(
            f"Descrição: {summary}"
            if summary
            else "A wiki não disponibilizou uma apresentação para esse herói."
        )

    try:
        ranked_hero = rank_client.find_ranked_hero(hero.name)
        if (
            ranked_hero is None
            and not question_has_hero_name_candidate(question)
        ):
            sections.append(
                "Ranking oficial: não encontrei taxas atuais para esse herói."
            )
        else:
            sections.append(rank_client.answer(hero.name, "hero_quality"))
    except RankLookupError as exc:
        sections.append(f"Ranking oficial indisponível: {exc}")
    return f"Perfil de {hero.name}\n" + "\n\n".join(sections)


def _conversational_response(question: str) -> str | None:
    normalized = normalize_text(question)
    words = normalize_text(question).split()
    if (
        normalized in FAREWELL_EXPRESSIONS
        or (
            len(words) <= 3
            and words
            and words[0] in {"tchau", "falou"}
        )
    ):
        return random.choice(FAREWELL_REPLIES)
    if _has_expression(words, NEW_THANKS_EXPRESSIONS):
        return random.choice(PRAISE_REPLIES)
    if _has_expression(words, HELP_EXPRESSIONS):
        return random.choice(HELP_REPLIES)
    if len(words) <= 3 and _has_expression(words, LAUGHTER_EXPRESSIONS):
        return "😄 Boa! O que mais você quer conversar?"
    return None


def _contextual_followup_response(
    question: str,
    previous_question: str | None,
    previous_answer: str | None = None,
) -> str | None:
    kind = _contextual_followup_kind(question)
    if kind == "recall":
        if previous_answer:
            return f"Minha resposta anterior foi: {previous_answer}"
        if previous_question:
            return (
                f"Consigo retomar o assunto ({previous_question}), mas não "
                "tenho a resposta completa guardada nesta conversa."
            )
        return "Ainda não tenho uma resposta anterior desta conversa para repetir."
    if kind == "you":
        return "Estou aqui e pronto para conversar 🙂 E você, como está?"
    if kind == "details":
        if previous_question:
            if previous_answer:
                return (
                    f"Retomando {previous_question}: {previous_answer} "
                    "Qual parte você quer detalhar?"
                )
            return (
                f"Claro! Sobre o assunto anterior ({previous_question}), "
                "você prefere um "
                "exemplo, uma explicação passo a passo ou uma comparação?"
            )
        return "Claro! Qual assunto você quer que eu explique melhor?"
    if kind == "why":
        if previous_question:
            if previous_answer:
                return (
                    f"Minha resposta anterior sobre {previous_question} foi: "
                    f"{previous_answer} Qual parte você quer entender melhor?"
                )
            return (
                f"Posso explicar o motivo sobre ({previous_question}). "
                "Qual parte da resposta anterior "
                "você quer que eu esclareça?"
            )
        return "Posso explicar; qual afirmação ou assunto você quer entender?"
    if kind == "short" and previous_question:
        return (
            f"Entendi. Continuando sobre ({previous_question}), diga qual "
            "detalhe ou próximo passo você quer explorar."
        )
    if kind == "reference" and previous_question:
        return (
            f"Continuando sobre ({previous_question}), posso trazer história, "
            "taxas ou habilidades. Qual desses você quer saber?"
        )
    if kind == "reference":
        return "Qual assunto ou personagem você quer comparar? Diga o nome para eu ajudar."
    return None


def _contextual_followup_kind(question: str) -> str | None:
    normalized = normalize_text(question)
    for prefix in ("pelo amor de deus ", "meu deus "):
        if normalized.startswith(prefix):
            normalized = normalized[len(prefix):]
            break
    words = normalized.split()
    if normalized in RECALL_FOLLOWUPS or _has_expression(
        words,
        RECALL_FOLLOWUPS,
    ):
        return "recall"
    if len(words) <= 4 and any(
        normalized == expression or normalized.startswith(f"{expression} ")
        for expression in YOU_FOLLOWUPS
    ):
        return "you"
    if normalized in {
        "mais detalhes", "explica melhor", "explique melhor", "como assim",
        "pode detalhar", "detalha", "nao entendi", "continua", "me explica",
    } or (len(words) <= 3 and _has_expression(words, DETAIL_FOLLOWUPS)):
        return "details"
    if normalized in WHY_FOLLOWUPS:
        return "why"
    if normalized in SHORT_CONTEXTUAL_REPLIES:
        return "short"
    if len(words) <= 3 and words[:1] == ["e"]:
        return "reference"
    return None


def answer_question(
    question: str,
    retriever: DialogueRetriever,
    rank_client: OfficialRankClient,
    crypto_client: CryptoClient,
    social_client: SocialClient,
    patch_notes_client: PatchNotesClient | None = None,
    news_client: TerraNewsClient | None = None,
    hero_wiki_client: HeroWikiClient | None = None,
    *,
    previous_question: str | None = None,
    previous_answer: str | None = None,
    recent_questions: tuple[str, ...] = (),
) -> str:
    question = _expand_chat_abbreviations(question)
    abbreviation_response = _abbreviation_response(question)
    if abbreviation_response is not None:
        return abbreviation_response
    source_disclosure_response = _source_disclosure_response(question)
    if source_disclosure_response is not None:
        return source_disclosure_response

    joke_response = answer_joke_request(question)
    if joke_response is not None:
        return joke_response
    if is_joke_setup(question):
        return "Não 🚫"

    compliment_request_response = _compliment_request_response(question)
    if compliment_request_response is not None:
        return compliment_request_response

    insult_response = _insult_response(question)
    if insult_response is not None:
        return insult_response

    news_response = _news_response(question, news_client)
    if news_response is not None:
        return news_response

    controversial_response = _controversial_ai_response(question)
    if controversial_response is not None:
        return controversial_response

    adult_topic_response = _adult_topic_response(question)
    if adult_topic_response is not None:
        return adult_topic_response

    wiki_client = hero_wiki_client
    if rank_metric_for_question(question) == "hero_list":
        wiki_client = wiki_client or HeroWikiClient()
        try:
            return wiki_client.format_hero_list()
        except HeroWikiLookupError as exc:
            return f"Não consegui consultar a lista completa de heróis: {exc}"

    asks_identity = is_hero_identification_question(question)
    asks_quality = is_hero_quality_question(question)
    asks_combo = is_hero_combo_question(question)
    greeting_response = _greeting_response(question)
    if greeting_response is not None:
        return greeting_response
    is_single_word_message = len(normalize_text(question).split()) == 1
    if asks_identity or asks_quality or asks_combo or is_single_word_message:
        wiki_client = wiki_client or HeroWikiClient()
        try:
            wiki_hero = wiki_client.find_hero(question)
        except HeroWikiLookupError as exc:
            return f"Não consegui conferir o catálogo de heróis agora: {exc}"
        if (
            wiki_hero is None
            and (asks_quality or asks_combo)
            and (recent_questions or previous_question)
        ):
            try:
                wiki_hero = _find_previous_hero(
                    question,
                    wiki_client,
                    previous_question,
                    recent_questions,
                )
            except HeroWikiLookupError as exc:
                return f"Não consegui retomar o herói da conversa: {exc}"
        if wiki_hero is not None:
            if asks_identity and not (asks_quality or asks_combo):
                return _hero_identity_response(
                    wiki_hero,
                    wiki_client,
                    rank_client,
                )
            if is_single_word_message and not (asks_quality or asks_combo):
                return _hero_identity_response(
                    wiki_hero,
                    wiki_client,
                    rank_client,
                )
            return _hero_profile_response(
                wiki_hero.name,
                wiki_hero,
                rank_client,
                patch_notes_client,
                wiki_client,
            )
        if question_mentions_hero_context(question):
            normalized_question = normalize_text(question).split()
            if asks_quality and any(
                word in {"herois", "personagens"}
                for word in normalized_question
            ):
                try:
                    return rank_client.answer(question, "hero_quality")
                except RankLookupError as exc:
                    return f"Não consegui consultar o ranking oficial agora: {exc}"
            return "Qual é o nome do herói para eu consultar?"
        if asks_combo:
            return "De qual herói você quer ver combos e sinergias?"

    social_tone_response = _social_tone_response(question)
    if social_tone_response is not None:
        return social_tone_response

    rank_metric = rank_metric_for_question(question)
    if rank_metric == "patch_changes":
        client = patch_notes_client or PatchNotesClient()
        try:
            return client.answer(question)
        except PatchNotesLookupError as exc:
            return f"Não consegui consultar as notas de patch agora: {exc}"

    if rank_metric is not None:
        try:
            if rank_metric in {
                "win_rate", "pick_rate", "ban_rate", "counter", "hero_stats",
            }:
                ranked_hero = rank_client.find_ranked_hero(question)
                if ranked_hero is None:
                    wiki_client = wiki_client or HeroWikiClient()
                    try:
                        contextual_hero = _find_previous_hero(
                            question,
                            wiki_client,
                            previous_question,
                            recent_questions,
                        )
                    except HeroWikiLookupError as exc:
                        return f"Não consegui retomar o herói da conversa: {exc}"
                    if contextual_hero is not None:
                        question = f"{contextual_hero.name} {question}"
                        ranked_hero = rank_client.find_ranked_hero(question)
                if ranked_hero is not None:
                    question = ranked_hero.name
                elif question_has_hero_name_candidate(question):
                    wiki_client = wiki_client or HeroWikiClient()
                    try:
                        wiki_hero = wiki_client.find_hero(question)
                    except HeroWikiLookupError as exc:
                        return f"Não consegui validar o nome na lista de heróis: {exc}"
                    if wiki_hero is not None:
                        return (
                            f"Reconheço {wiki_hero.name} na lista completa, mas "
                            "o ranking oficial não trouxe taxas atuais para ele."
                        )
                    return (
                        "Não reconheci esse nome na lista completa de heróis. "
                        "Confira a grafia ou peça a lista atual."
                    )
            return rank_client.answer(question, rank_metric)
        except RankLookupError as exc:
            return f"Não consegui consultar o ranking oficial agora: {exc}"

    currency_query = currency_query_for_question(question)
    if currency_query is not None:
        try:
            return crypto_client.answer(currency_query)
        except CryptoLookupError as exc:
            return f"Não consegui consultar as cotações agora: {exc}"

    if social_question_for_community(question):
        try:
            return social_client.answer()
        except SocialLookupError as exc:
            return (
                f"Não consegui consultar os links atuais da IMPERIUMz: {exc} "
                f"Consulte {SOCIALS_PAGE_URL}"
            )

    conversational_response = _conversational_response(question)
    if conversational_response is not None:
        return conversational_response

    contextual_response = _contextual_followup_response(
        question,
        previous_question,
        previous_answer,
    )
    if contextual_response is not None:
        return contextual_response

    answer = retriever.find_answer(question)
    return answer if answer is not None else UNKNOWN_ANSWER


def main() -> None:
    retriever = DialogueRetriever(load_dialogues(DATA_PATH))
    rank_client = OfficialRankClient()
    crypto_client = CryptoClient()
    social_client = SocialClient()
    patch_notes_client = PatchNotesClient()
    news_client = TerraNewsClient()
    hero_wiki_client = HeroWikiClient()
    print(
        "Imperium AI: Oi! Sou uma IA de conversa sobre MLBB e comunidade. "
        "Digite 'sair' para encerrar."
    )

    while True:
        try:
            question = input("Você: ").strip()
        except EOFError:
            print()
            break

        if question.casefold() in {"sair", "tchau", "até mais", "ate mais"}:
            print("Imperium: Até mais! Boa sorte por aí.")
            break
        if not question:
            continue

        answer = answer_question(
            question,
            retriever,
            rank_client,
            crypto_client,
            social_client,
            patch_notes_client,
            news_client,
            hero_wiki_client,
        )
        print(f"Imperium: {answer}")


if __name__ == "__main__":
    main()
