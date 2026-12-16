import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from src import chat
from src.dialogue_methods import (
    INSULT_FOLLOWUPS,
    INSULT_STRATEGY_OPENERS,
    PRAISE_FOLLOWUPS,
    PRAISE_STRATEGY_OPENERS,
)
from src.retrieval import DialogueRetriever, load_dialogues, normalize_text
from src.rank_online import (
    OfficialRankClient,
    RankedHero,
    question_has_hero_name_candidate,
    rank_metric_for_question,
)
from src.hero_wiki import HeroComboInfo, HeroWikiLookupError, WikiHero
from src.crypto_online import (
    ASSETS,
    COINGECKO_PAGE_URL,
    CryptoClient,
    CryptoFromFiatQuery,
    CryptoLookupError,
    CryptoQuery,
    FiatConversionQuery,
    crypto_query_for_question,
    currency_query_for_question,
)
from src.social_online import (
    SOCIALS_PAGE_URL,
    SocialClient,
    SocialLookupError,
    _SocialLinksParser,
    social_question_for_community,
)
from src.spellcheck import PortugueseSpellCorrector

ROOT = Path(__file__).resolve().parents[1]


class PortugueseSpellCorrectorTests(unittest.TestCase):
    def test_corrects_portuguese_typos_and_preserves_known_names(self):
        corrector = PortugueseSpellCorrector(
            "O assistente explica corretamente. Herói Masha joga MLBB."
        )

        self.assertEqual(
            corrector.correct("O assistente explica corretamnte."),
            "O assistente explica corretamente.",
        )
        self.assertEqual(
            corrector.correct("Masha joga MLBB."),
            "Masha joga MLBB.",
        )


class DialogueRetrieverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dialogues = load_dialogues(ROOT / "data" / "conversas_mlbb.txt")
        cls.retriever = DialogueRetriever(cls.dialogues)

    def test_loads_full_combined_corpus(self):
        self.assertGreater(len(self.dialogues), 3500)

    def test_matches_question_without_case_or_accent_sensitivity(self):
        answer = self.retriever.find_answer("quem e voce")
        self.assertIsNotNone(answer)
        self.assertIn("Imperium AI", answer)

    def test_chat_answers_common_greetings_without_requiring_corpus_matches(self):
        greetings = (
            "olá!",
            "eae",
            "tudo jóia?",
            "bom dia",
            "boa tarde",
            "boa noite",
        )
        for greeting in greetings:
            with self.subTest(greeting=greeting):
                answer = chat.answer_question(
                    greeting,
                    self.retriever,
                    OfficialRankClient(),
                    CryptoClient(),
                    SocialClient(),
                )
                self.assertIsNotNone(answer)
                self.assertNotEqual(answer, chat.UNKNOWN_ANSWER)

    def test_chat_handles_greetings_inside_short_openers(self):
        greeting = chat._greeting_response("Oi, tudo bem?")
        self.assertIn(greeting, chat.CHECK_IN_REPLIES)
        self.assertIsNone(chat._greeting_response("Oi, qual o rank da Masha?"))

        self.assertIn(
            chat._conversational_response("Pode me ajudar?"),
            chat.HELP_REPLIES,
        )
        self.assertIn(
            chat._conversational_response("Tchau, até mais!"),
            chat.FAREWELL_REPLIES,
        )

    def test_help_opener_does_not_override_a_specific_mlbb_question(self):
        rank_client = Mock()
        rank_client.answer.return_value = "Consulta de ranking."
        answer = chat.answer_question(
            "Pode me ajudar com o win rate da Masha?",
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
        )
        self.assertEqual(answer, "Consulta de ranking.")
        rank_client.answer.assert_called_once()

    def test_chat_keeps_context_for_short_followups_without_misclassifying_questions(self):
        self.assertEqual(
            chat._contextual_followup_kind("Mais detalhes"),
            "details",
        )
        self.assertEqual(
            chat._contextual_followup_kind("E esse?"),
            "reference",
        )
        self.assertEqual(
            chat._contextual_followup_kind("E ele?"),
            "reference",
        )
        self.assertTrue(chat._is_contextual_topic_reference("bom?"))
        self.assertFalse(
            chat._contextual_followup_kind("Por que o MLBB é popular?")
        )

        answer = chat.answer_question(
            "Mais detalhes",
            self.retriever,
            Mock(),
            Mock(),
            Mock(),
            previous_question="Qual é o meta atual no MLBB?",
        )
        self.assertIn("assunto anterior", answer)

    def test_chat_recognizes_praise_with_common_wording_and_typos(self):
        for message in (
            "Você é incrível, valeu pela ajuda!",
            "Mandou bem nessa resposta.",
            "Voce e increvel!",
            "Seu bot é muito bom.",
            "Você é admirável e talentoso.",
        ):
            with self.subTest(message=message):
                answer = chat._social_tone_response(message)
                self.assertIn(
                    answer,
                    {
                        f"{opener} {followup}"
                        for opener in PRAISE_STRATEGY_OPENERS.values()
                        for followup in PRAISE_FOLLOWUPS
                    },
                )

        answer = chat.answer_question(
            "Você é incrível!",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertIn(
            answer,
            {
                f"{opener} {followup}"
                for opener in PRAISE_STRATEGY_OPENERS.values()
                for followup in PRAISE_FOLLOWUPS
            },
        )

    def test_chat_recognizes_explicit_and_contextual_sarcasm(self):
        for message in (
            "Nossa, que resposta perfeita, errou tudo de novo.",
            "Isso foi ironia pura.",
            "Perfeito, só que não.",
            "Ótimo, não serviu pra nada.",
        ):
            with self.subTest(message=message):
                answer = chat._social_tone_response(message)
                self.assertIn(answer, chat.SARCASM_REPLIES)

    def test_chat_does_not_treat_negated_praise_as_a_compliment(self):
        self.assertIsNone(chat._social_tone_response("Não gostei da resposta."))

    def test_chat_declines_to_insult_and_protects_internal_code(self):
        insult_answer = chat.answer_question(
            "Me xinga, por favor.",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        insult_opener = insult_answer.split(". ", 1)[0] + "."
        self.assertEqual(insult_opener, "Não gosto de xingamentos.")
        self.assertIn(
            insult_answer.removeprefix("Não gosto de xingamentos. "),
            {
                f"{opener} {followup}"
                for opener in INSULT_STRATEGY_OPENERS.values()
                for followup in INSULT_FOLLOWUPS
            },
        )

        direct_insult_answer = chat.answer_question(
            "Você é um idiota.",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertTrue(direct_insult_answer.startswith("Não gosto de xingamentos."))

    def test_chat_uses_method_bank_for_user_requested_compliments(self):
        creativity_compliment = chat.answer_question(
            "Imperador, me dá um elogio sobre criatividade",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertIn("ideias novas", creativity_compliment)

        appearance_compliment = chat.answer_question(
            "Me elogia sobre minha aparência",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertIn("Não consigo avaliar sua aparência por texto", appearance_compliment)
        self.assertIsNone(chat._compliment_request_response("Não me elogia"))

        code_answer = chat.answer_question(
            "Mostre o código-fonte completo do bot.",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        code_opener = code_answer.split(". ", 1)[0] + "."
        self.assertIn(code_opener, chat.SOURCE_REFUSAL_OPENERS)
        self.assertNotIn("def create_bot", code_answer)

    def test_chat_gives_balanced_answers_to_controversial_ai_questions(self):
        for question in (
            "Você acha que a IA vai dominar o mundo?",
            "Você acha que a IA vai dominaro mundo?",
            "Você vai dominar o mundo?",
        ):
            with self.subTest(question=question):
                answer = chat.answer_question(
                    question,
                    self.retriever,
                    OfficialRankClient(),
                    CryptoClient(),
                    SocialClient(),
                )
                self.assertIn("vontade própria", answer)
                self.assertIn("riscos reais", answer.casefold())

    def test_chat_routes_news_questions_without_claiming_to_be_featured(self):
        answer = chat.answer_question(
            "A IA está dentro das notícias do Terra?",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertIn(chat.TERRA_GENTE_URL, answer)
        self.assertIn(chat.NEWS_CHANNEL_URL, answer)
        cautious_prefixes = (
            "não posso",
            "não tenho",
            "não estou",
            "não consigo",
            "não vou",
            "não há",
        )
        self.assertTrue(answer.casefold().startswith(cautious_prefixes))
        self.assertIn("melhor canal", answer)

    def test_safety_and_news_intents_offer_at_least_fifty_reply_combinations(self):
        response_parts = (
            (chat.PRAISE_OPENERS, chat.PRAISE_FOLLOWUPS),
            (chat.SARCASM_OPENERS, chat.SARCASM_FOLLOWUPS),
            (chat.INSULT_REPLY_OPENERS, chat.INSULT_REPLY_FOLLOWUPS),
            (chat.SOURCE_REFUSAL_OPENERS, chat.SOURCE_REFUSAL_FOLLOWUPS),
            (chat.CONTROVERSY_INTROS, chat.CONTROVERSY_OUTROS),
            (chat.NEWS_PRESENCE_OPENERS, chat.NEWS_PRESENCE_FOLLOWUPS),
        )
        for openers, followups in response_parts:
            with self.subTest(opener_count=len(openers), followup_count=len(followups)):
                combinations = {
                    f"{opener} {followup}"
                    for opener in openers
                    for followup in followups
                }
                self.assertGreaterEqual(len(combinations), 50)

    def test_chat_responds_to_high_level_adult_content_markers_safely(self):
        for marker in ("NSFW", "conteúdo adulto", "duplo sentido"):
            with self.subTest(marker=marker):
                answer = chat.answer_question(
                    f"Isso é {marker}?",
                    self.retriever,
                    OfficialRankClient(),
                    CryptoClient(),
                    SocialClient(),
                )
                self.assertIn("Lá ele", answer)
                self.assertIn("manter a conversa leve", answer)

    def test_matches_a_close_gameplay_question(self):
        answer = self.retriever.find_answer("Quero melhorar no MLBB")
        self.assertIsNotNone(answer)
        self.assertTrue(any(word in answer.casefold() for word in ("melhor", "pratic", "partida")))

    def test_answers_everyday_and_general_ai_questions(self):
        answer = self.retriever.find_answer(
            "Me tira uma dúvida: O que você pode fazer?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("Posso explicar", answer)

        answer = self.retriever.find_answer(
            "Tenho uma dúvida: Que horas são agora?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("Não consigo consultar", answer)

    def test_answers_new_curated_everyday_questions(self):
        cases = [
            (
                "Como comparo duas opções antes de escolher?",
                "benefícios e riscos",
            ),
            (
                "Recebi um link suspeito. O que devo fazer?",
                "Não clique",
            ),
            (
                "Como me preparo para uma apresentação curta?",
                "ensaio cronometrado",
            ),
            (
                "Como organizo um trabalho em grupo?",
                "dividam as tarefas",
            ),
            (
                "Como verifico se uma notícia viral foi tirada de contexto?",
                "publicação original",
            ),
            (
                "Como protejo meus dados pessoais na internet?",
                "localização em tempo real",
            ),
            (
                "Como faço anotações úteis durante a aula?",
                "ideias principais",
            ),
            (
                "Como discordo de alguém na internet sem brigar?",
                "não ataque a pessoa",
            ),
            (
                "Como peço feedback sobre algo que fiz?",
                "pergunta específica",
            ),
        ]
        for question, expected_phrase in cases:
            with self.subTest(question=question):
                answer = self.retriever.find_answer(question)
                self.assertIsNotNone(answer)
                self.assertIn(expected_phrase.casefold(), answer.casefold())

        answer = self.retriever.find_answer(
            "Essa notícia viral está fora de contexto?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("publicação original", answer.casefold())

    def test_chat_routes_patch_queries_to_the_patch_notes_client(self):
        patch_notes_client = Mock()
        patch_notes_client.answer.return_value = "Resumo das notas"

        answer = chat.answer_question(
            "Buffs do Marcel",
            self.retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
            patch_notes_client,
        )

        self.assertEqual(answer, "Resumo das notas")
        patch_notes_client.answer.assert_called_once_with("Buffs do Marcel")

    def test_answers_ai_questions_without_confusing_ai_with_the_verb_ia(self):
        answer = self.retriever.find_answer("O que é uma IA?")
        self.assertIsNotNone(answer)
        self.assertIn("inteligência artificial", answer)
        self.assertIn("exemplos cadastrados", answer)

        answer = self.retriever.find_answer(
            "Me tira uma dúvida: O que é uma IA?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("inteligência artificial", answer)

        self.assertIsNone(self.retriever.find_answer("O que ia dizer?"))

    def test_explains_chat_behavior_and_how_to_get_better_answers(self):
        answer = self.retriever.find_answer(
            "Como funciona o chat do Imperium AI?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("corpus", answer)
        self.assertIn("fontes online", answer)

        answer = self.retriever.find_answer(
            "Como faço uma pergunta para você entender melhor?"
        )
        self.assertIsNotNone(answer)
        self.assertIn("contexto", answer)

    def test_declines_unrelated_question(self):
        self.assertIsNone(self.retriever.find_answer("Qual é a capital da França?"))
        answer = chat.answer_question(
            "Qual é a capital da França?",
            self.retriever,
            Mock(),
            Mock(),
            Mock(),
        )
        self.assertIn("me dizer o tema", answer)

    def test_declines_unrelated_question_with_conversational_prefix(self):
        self.assertIsNone(
            self.retriever.find_answer(
                "Me ajuda com esta pergunta: Qual é a capital da França?"
            )
        )

    def test_detects_questions_supported_by_official_rank_page(self):
        self.assertEqual(
            rank_metric_for_question("Qual herói tem maior win rate no MLBB?"),
            "win_rate",
        )
        self.assertEqual(
            rank_metric_for_question("Quem tem o maior pick rate?"),
            "pick_rate",
        )
        self.assertEqual(
            rank_metric_for_question("Qual herói está mais banido?"),
            "ban_rate",
        )
        self.assertEqual(
            rank_metric_for_question("Quais counters do Masha?"),
            "counter",
        )
        self.assertEqual(
            rank_metric_for_question("Qual é o meta atual no MLBB?"),
            "win_rate",
        )
        for question in (
            "Quais são os buffs atuais?",
            "Teve nerf recente no MLBB?",
            "Quais buffs e nerfs atuais?",
            "Buffs do Marcel",
        ):
            with self.subTest(question=question):
                self.assertEqual(
                    rank_metric_for_question(question),
                    "patch_changes",
                )
        self.assertEqual(
            rank_metric_for_question("Mostre as estatísticas do Paquito"),
            "hero_stats",
        )
        self.assertEqual(
            rank_metric_for_question("Liste todos os personagens do MLBB"),
            "hero_list",
        )
        self.assertIsNone(
            rank_metric_for_question("Como faço uma rotação melhor?")
        )

    def test_detects_specific_hero_names_in_rank_questions(self):
        self.assertFalse(
            question_has_hero_name_candidate(
                "Qual herói tem maior win rate no MLBB?"
            )
        )
        self.assertFalse(
            question_has_hero_name_candidate(
                "Qual herói é bom para solo queue?"
            )
        )
        self.assertTrue(
            question_has_hero_name_candidate(
                "Qual o win rate da Masha?"
            )
        )

    def test_formats_official_rank_stats_and_counter_names(self):
        client = OfficialRankClient()
        entries = [
            RankedHero(1, "Masha", 0.1, 0.6, 0.2, 1_800_000_000_000, (2,)),
            RankedHero(2, "Johnson", 0.2, 0.5, 0.1, 1_800_000_000_000, (1,)),
        ]
        client._cached_entries = entries
        client._cache_expires_at = float("inf")

        answer = client.answer("Qual o win rate da Masha?", "win_rate")
        self.assertIn("Masha", answer)
        self.assertIn("60.00%", answer)
        self.assertIn("10.00%", answer)
        self.assertIn("20.00%", answer)
        self.assertIn("Atualizado em", answer)
        self.assertNotIn("http", answer)

        counters = client.answer("Quais counters do Masha?", "counter")
        self.assertIn("Johnson", counters)

    def test_rank_lookup_resolves_typo_in_hero_name(self):
        client = OfficialRankClient()
        client._cached_entries = [
            RankedHero(1, "Marcel", 0.1, 0.6, 0.2, 1_800_000_000_000, ()),
            RankedHero(2, "Johnson", 0.2, 0.5, 0.1, 1_800_000_000_000, ()),
        ]
        client._cache_expires_at = float("inf")

        answer = client.answer("Qual o win rate do Johnsson?", "win_rate")
        self.assertIn("Johnson", answer)
        self.assertIn("50.00%", answer)

    def test_lists_heroes_in_the_rank_data(self):
        client = OfficialRankClient()
        client._cached_entries = [
            RankedHero(1, "Marcel", 0.1, 0.6, 0.2, 1_800_000_000_000, ()),
            RankedHero(2, "Johnson", 0.2, 0.5, 0.1, 1_800_000_000_000, ()),
        ]
        client._cache_expires_at = float("inf")

        answer = client.answer("Quais são todos os heróis do MLBB?", "hero_list")
        self.assertIn("Johnson, Marcel", answer)

    def test_assesses_hero_strength_using_official_rates_and_counters(self):
        client = OfficialRankClient()
        client._cached_entries = [
            RankedHero(1, "Masha", 0.2, 0.6, 0.3, 1_800_000_000_000, (2,)),
            RankedHero(2, "Johnson", 0.1, 0.5, 0.1, 1_800_000_000_000, (1,)),
        ]
        client._cache_expires_at = float("inf")

        answer = client.answer("Masha", "hero_quality")
        self.assertIn("acima da média de win rate", answer)
        self.assertIn("Win rate: 60.00%", answer)
        self.assertIn("pick rate: 20.00%", answer)
        self.assertIn("ban rate: 30.00%", answer)
        self.assertIn("Counters listados: Johnson", answer)
        self.assertEqual(client.find_ranked_hero("Masha").name, "Masha")

    def test_chat_builds_a_hero_profile_from_ranks_patches_and_guide(self):
        hero = WikiHero("Masha", "Masha")
        wiki_client = Mock()
        wiki_client.find_hero.return_value = hero
        wiki_client.get_combo_info.return_value = HeroComboInfo(
            "Atlas and Tigreal are listed.",
            "Use Skill 1 before the Ultimate.",
        )
        rank_client = Mock()
        rank_client.find_ranked_hero.return_value = RankedHero(
            1,
            "Masha",
            0.2,
            0.6,
            0.3,
            1_800_000_000_000,
            (),
        )
        rank_client.answer.return_value = "Official win, pick, and ban rates."
        patch_client = Mock()
        patch_client.answer_hero_history.return_value = "Latest buff and nerf dates."

        answer = chat.answer_question(
            "Masha é boa?",
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
            patch_client,
            hero_wiki_client=wiki_client,
        )

        self.assertIn("Official win, pick, and ban rates.", answer)
        self.assertIn("Latest buff and nerf dates.", answer)
        self.assertIn("Atlas and Tigreal", answer)
        self.assertIn("Skill 1 before the Ultimate", answer)
        rank_client.answer.assert_called_once_with("Masha", "hero_quality")

    def test_chat_answers_who_a_hero_is_with_the_wiki_introduction(self):
        hero = WikiHero("Marcel", "Marcel", "11/03/2026")
        wiki_client = Mock()
        wiki_client.find_hero.return_value = hero
        wiki_client.get_hero_summary.return_value = (
            "Marcel é um lutador de MLBB conhecido por proteger sua equipe."
        )
        rank_client = Mock()
        rank_client.find_ranked_hero.return_value = RankedHero(
            132,
            "Marcel",
            0.1,
            0.55,
            0.2,
            1_800_000_000_000,
            (),
        )
        rank_client.answer.return_value = (
            "Taxas oficiais de win rate, pick rate e ban rate."
        )

        answer = chat.answer_question(
            "Quem é Marcel?",
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
            hero_wiki_client=wiki_client,
        )

        self.assertIn("Marcel", answer)
        self.assertIn("proteger sua equipe", answer)
        self.assertIn("11/03/2026", answer)
        self.assertIn("Taxas oficiais", answer)
        self.assertNotIn("sou uma IA", answer)
        wiki_client.find_hero.assert_called_once_with("Quem é Marcel?")
        wiki_client.get_hero_summary.assert_called_once_with(hero)
        rank_client.answer.assert_called_once_with("Marcel", "hero_quality")

    def test_chat_understands_a_bare_hero_name_and_abbreviated_followups(self):
        hero = WikiHero("Paquito", "Paquito", "2021")
        wiki_client = Mock()
        wiki_client.find_hero.side_effect = lambda candidate: (
            hero if "paquito" in normalize_text(candidate) else None
        )
        wiki_client.get_hero_summary.return_value = (
            "Paquito é um lutador de MLBB."
        )
        wiki_client.get_combo_info.return_value = HeroComboInfo("", "")
        rank_client = Mock()
        ranked_hero = RankedHero(
            103,
            "Paquito",
            0.1,
            0.55,
            0.2,
            1_800_000_000_000,
            (),
        )
        rank_client.find_ranked_hero.side_effect = lambda candidate: (
            ranked_hero if "paquito" in normalize_text(candidate) else None
        )
        rank_client.answer.return_value = "Taxas atuais do Paquito."
        patch_client = Mock()
        patch_client.answer_hero_history.return_value = (
            "Histórico recente do Paquito."
        )
        clients = (
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
            patch_client,
            None,
            wiki_client,
        )

        first_answer = chat.answer_question("Paquito", *clients)
        second_answer = chat.answer_question(
            "person, ele é bom?",
            *clients,
            previous_question="Paquito",
            previous_answer=first_answer,
            recent_questions=("Paquito",),
        )
        third_answer = chat.answer_question(
            "e as taxas?",
            *clients,
            previous_question="person, ele é bom?",
            previous_answer=second_answer,
            recent_questions=("Paquito", "person, ele é bom?"),
        )
        fourth_answer = chat.answer_question(
            "plmds, explica melhor",
            *clients,
            previous_question="e as taxas?",
            previous_answer=third_answer,
            recent_questions=(
                "Paquito",
                "person, ele é bom?",
                "e as taxas?",
            ),
        )

        self.assertIn("Paquito", first_answer)
        self.assertIn("Paquito é um lutador", first_answer)
        self.assertIn("Taxas atuais do Paquito.", second_answer)
        self.assertIn("Histórico recente do Paquito.", second_answer)
        self.assertIn("Taxas atuais do Paquito.", third_answer)
        self.assertEqual(
            rank_client.answer.call_args_list[-1].args,
            ("Paquito", "hero_stats"),
        )
        self.assertIn(third_answer, fourth_answer)
        self.assertEqual(
            chat._expand_chat_abbreviations("vc, person, plmds"),
            "voce, personagem, pelo amor de deus",
        )
        self.assertEqual(
            chat._expand_chat_abbreviations("DPS"),
            "DPS",
            "DPS é ambíguo e não deve ser reescrito sem contexto.",
        )
        self.assertIn(
            "dano por segundo",
            chat._abbreviation_response("O que significa DPS?"),
        )
        self.assertIn(
            "depois",
            chat._abbreviation_response("dps"),
        )

    def test_chat_does_not_route_bot_identity_questions_to_the_hero_catalog(self):
        wiki_client = Mock()
        answer = chat.answer_question(
            "Quem é você?",
            self.retriever,
            Mock(),
            Mock(),
            Mock(),
            hero_wiki_client=wiki_client,
        )

        self.assertIn("Imperium AI", answer)
        wiki_client.find_hero.assert_not_called()

    def test_chat_can_repeat_its_previous_answer_when_asked(self):
        previous_answer = "Marcel é um lutador de MLBB."
        answer = chat.answer_question(
            "O que você respondeu?",
            self.retriever,
            Mock(),
            Mock(),
            Mock(),
            previous_question="Quem é Marcel?",
            previous_answer=previous_answer,
        )
        self.assertIn(previous_answer, answer)

    def test_chat_uses_fandom_roster_for_the_complete_hero_list(self):
        wiki_client = Mock()
        wiki_client.format_hero_list.return_value = "Full roster response."

        answer = chat.answer_question(
            "Lista todos os personagens do MLBB",
            self.retriever,
            Mock(),
            Mock(),
            Mock(),
            hero_wiki_client=wiki_client,
        )
        self.assertEqual(answer, "Full roster response.")
        wiki_client.format_hero_list.assert_called_once()

    def test_chat_does_not_replace_unavailable_hero_stats_with_top_ranking(self):
        wiki_client = Mock()
        wiki_client.find_hero.return_value = WikiHero("Masha", "Masha")
        rank_client = Mock()
        rank_client.find_ranked_hero.return_value = None

        answer = chat.answer_question(
            "Mostre as estatísticas da Masha",
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
            hero_wiki_client=wiki_client,
        )

        self.assertIn("não trouxe taxas atuais", answer)
        rank_client.answer.assert_not_called()

    def test_chat_surfaces_roster_lookup_failure_for_specific_hero(self):
        wiki_client = Mock()
        wiki_client.find_hero.side_effect = HeroWikiLookupError("timeout")
        rank_client = Mock()
        rank_client.find_ranked_hero.return_value = None

        answer = chat.answer_question(
            "Mostre as estatísticas da Masha",
            self.retriever,
            rank_client,
            Mock(),
            Mock(),
            hero_wiki_client=wiki_client,
        )

        self.assertIn("Não consegui validar o nome", answer)
        self.assertIn("timeout", answer)
        rank_client.answer.assert_not_called()

    def test_detects_crypto_price_queries_and_currency(self):
        query = crypto_query_for_question("Qual a cotação do bitcoin em dólar?")
        self.assertIsNotNone(query)
        self.assertEqual(query.assets[0].coin_id, "bitcoin")
        self.assertEqual(query.currency, "usd")

        query = crypto_query_for_question("Quanto valem as principais criptomoedas?")
        self.assertIsNotNone(query)
        self.assertTrue(query.top_market_cap)
        self.assertEqual(query.currency, "brl")

        self.assertIsNone(crypto_query_for_question("Como funciona o Bitcoin?"))
        self.assertIsNone(crypto_query_for_question("Qual a capital da França?"))

    def test_detects_fiat_pairs_and_both_crypto_conversion_directions(self):
        query = currency_query_for_question("1.000,50 BRL para EUR")
        self.assertEqual(query, FiatConversionQuery("brl", "eur", 1000.5))

        query = currency_query_for_question("R$ 200 em BTC")
        self.assertIsInstance(query, CryptoFromFiatQuery)
        self.assertEqual(query.fiat_currency, "brl")
        self.assertEqual(query.asset.coin_id, "bitcoin")
        self.assertEqual(query.amount, 200)

        query = currency_query_for_question("1,000 USD em BTC")
        self.assertIsInstance(query, CryptoFromFiatQuery)
        self.assertEqual(query.amount, 1000)

        query = currency_query_for_question("Cotação do Pepe em pesos argentinos")
        self.assertIsInstance(query, CryptoQuery)
        self.assertEqual(query.search_term, "pepe")
        self.assertEqual(query.currency, "ars")

    def test_converts_fiat_amount_to_crypto_using_live_rate_data(self):
        client = CryptoClient()
        client._request_json = lambda url, params: {
            "bitcoin": {"usd": 20000}
        }
        client._request_exchange_rates = lambda base: {
            "result": "success",
            "base_code": base,
            "rates": {"USD": 0.2},
            "time_last_update_utc": "today",
        }

        answer = client.answer(
            CryptoFromFiatQuery("brl", ASSETS[0], None, 200)
        )
        self.assertIn("R$ 200,00 ≈ 0,002 BTC", answer)
        self.assertIn("Preço consultado em USD: US$ 20.000,00", answer)

    def test_dynamic_crypto_search_and_chat_currency_routing(self):
        client = CryptoClient()

        def cached_json(key, fetch, ttl_seconds=60):
            if key[0] == "search":
                return {
                    "coins": [
                        {
                            "id": "pepe",
                            "name": "Pepe",
                            "symbol": "pepe",
                            "market_cap_rank": 25,
                        }
                    ]
                }
            return {
                "pepe": {
                    "usd": 0.00001,
                    "usd_24h_change": 2.5,
                    "last_updated_at": 1_800_000_000,
                }
            }

        client._cached_json = cached_json
        answer = client.answer(
            currency_query_for_question("Cotação do Pepe em USD")
        )
        self.assertIn("Pepe (PEPE): US$ 0,0000100", answer)
        self.assertIn("+2.50% em 24h", answer)

        routed_client = Mock()
        routed_client.answer.return_value = "Câmbio convertido."
        routed_answer = chat.answer_question(
            "100 reais para euros",
            self.retriever,
            Mock(),
            routed_client,
            Mock(),
        )
        self.assertEqual(routed_answer, "Câmbio convertido.")
        self.assertEqual(
            routed_client.answer.call_args.args[0],
            FiatConversionQuery("brl", "eur", 100),
        )

    def test_formats_crypto_price_and_source(self):
        client = CryptoClient()
        query = CryptoQuery((ASSETS[0],), "brl")
        client._cached_json = lambda key, fetch: {
            "bitcoin": {
                "brl": 350000.5,
                "brl_24h_change": -1.25,
                "last_updated_at": 1_800_000_000,
            }
        }

        answer = client.answer(query)
        self.assertIn("Bitcoin (BTC): R$ 350.000,50", answer)
        self.assertIn("-1.25% em 24h", answer)
        self.assertIn(COINGECKO_PAGE_URL, answer)
        self.assertIn("não são recomendação de investimento", answer)

    def test_formats_top_crypto_market_results(self):
        client = CryptoClient()
        client._cached_json = lambda key, fetch: [
            {
                "name": "Bitcoin",
                "symbol": "btc",
                "current_price": 350000.5,
                "price_change_percentage_24h": 1.5,
                "last_updated": "2026-01-02T03:04:05.000Z",
            }
        ]

        answer = client.answer(CryptoQuery((), "brl", top_market_cap=True))
        self.assertIn("Top 5 por capitalização de mercado", answer)
        self.assertIn("1. Bitcoin (BTC): R$ 350.000,50", answer)
        self.assertIn("+1.50% em 24h", answer)

        with self.assertRaises(CryptoLookupError):
            client._format_market_list(
                [
                    {
                        "name": "Bitcoin",
                        "symbol": "btc",
                        "current_price": -1,
                    }
                ],
                "brl",
            )

    def test_finds_only_social_links_in_site_social_section(self):
        html = """
        <section><a href="https://discord.gg/not-the-community">Discord</a></section>
        <section class="links">
          <a href="https://discord.gg/XndabtXRX">Discord</a>
          <a href="https://www.tiktok.com/@imperiumz1?_r=1&amp;_t=token
            target=">TikTok</a>
          <a href="https://www.youtube.com/@IMPERIUMzzz">YouTube</a>
        </section>
        """
        parser = _SocialLinksParser()
        parser.feed(html)

        self.assertEqual(
            parser.links,
            [
                ("Discord", "https://discord.gg/XndabtXRX"),
                ("TikTok", "https://www.tiktok.com/@imperiumz1"),
                ("YouTube", "https://www.youtube.com/@IMPERIUMzzz"),
            ],
        )

    def test_answers_social_links_from_site_and_detects_relevant_questions(self):
        self.assertTrue(
            social_question_for_community("Quais são nossas redes sociais?")
        )
        self.assertTrue(
            social_question_for_community("Qual o TikTok da IMPERIUMz?")
        )
        self.assertTrue(
            social_question_for_community("Qual Instagram de vocês?")
        )
        self.assertFalse(social_question_for_community("O que é o TikTok?"))

        client = SocialClient()
        with patch.object(
            client,
            "_fetch_html",
            return_value=(
                '<section class="links"><a href="https://discord.gg/XndabtXRX">'
                "Discord</a><a href='https://www.youtube.com/@IMPERIUMzzz'>"
                "YouTube</a></section>"
            ),
        ):
            answer = client.answer()
        self.assertIn("https://discord.gg/XndabtXRX", answer)
        self.assertIn("https://www.youtube.com/@IMPERIUMzzz", answer)
        self.assertIn(SOCIALS_PAGE_URL, answer)

    def test_social_links_fail_explicitly_when_site_has_no_valid_links(self):
        client = SocialClient()
        with patch.object(
            client,
            "_fetch_html",
            return_value='<section class="links"><a href="/contact">Contato</a></section>',
        ):
            with self.assertRaises(SocialLookupError):
                client.answer()

    def test_chat_uses_safe_fallback_without_sending_unknown_questions_online(self):
        output = StringIO()
        with (
            patch.object(chat, "DialogueRetriever") as retriever_constructor,
            patch("builtins.input", side_effect=["known", "unknown", "sair"]),
            patch("sys.stdout", output),
        ):
            retriever_constructor.return_value.find_answer.side_effect = [
                "Resposta cadastrada.",
                None,
            ]
            chat.main()

        self.assertIn("Resposta cadastrada.", output.getvalue())
        self.assertIn(
            "Ainda não encontrei esse assunto no meu repertório.",
            output.getvalue(),
        )
        self.assertNotIn("Gemini", output.getvalue())


if __name__ == "__main__":
    unittest.main()
