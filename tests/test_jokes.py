import unittest
from unittest.mock import patch

from src.chat import DATA_PATH, answer_question
from src.crypto_online import CryptoClient
from src.jokes import (
    JOKES,
    answer_joke_request,
    is_joke_request,
    is_joke_setup,
)
from src.retrieval import DialogueRetriever, load_dialogues
from src.rank_online import OfficialRankClient
from src.social_online import SocialClient


class JokeTests(unittest.TestCase):
    def test_detects_incomplete_know_what_setups_in_three_languages(self):
        for setup in (
            "Você sabe o que...",
            "Você sabe o que é...?",
            "Vc sabe oq?",
            "Do you know what...",
            "¿Sabes qué...?",
        ):
            with self.subTest(setup=setup):
                self.assertTrue(is_joke_setup(setup))

    def test_does_not_treat_complete_information_questions_as_joke_setups(self):
        for question in (
            "Você sabe o que é win rate?",
            "Do you know what MLBB is?",
            "¿Sabes qué significa MLBB?",
        ):
            with self.subTest(question=question):
                self.assertFalse(is_joke_setup(question))

    def test_joke_requests_return_original_clean_jokes(self):
        self.assertEqual(len(JOKES), 25)
        self.assertTrue(is_joke_request("Me conta uma piada"))
        self.assertTrue(is_joke_request("plmds faz uma piada"))
        for request in (
            "Faz uma piada",
            "Pode fazer uma piada?",
            "Por favor, me conta piada",
            "Manda uma piada",
        ):
            with self.subTest(request=request):
                self.assertTrue(is_joke_request(request))
        with patch("src.jokes.random.choice", return_value=JOKES[0]):
            self.assertEqual(
                answer_joke_request("Me conta uma piada"),
                "Por que o livro de matemática ficou triste?\n"
                "Porque estava cheio de problemas.",
            )
        self.assertIsNone(answer_joke_request("Me ajuda com uma dúvida"))

    def test_chat_answers_a_joke_setup_with_no_and_an_emoji(self):
        retriever = DialogueRetriever(load_dialogues(DATA_PATH))
        answer = answer_question(
            "Você sabe o que é...?",
            retriever,
            OfficialRankClient(),
            CryptoClient(),
            SocialClient(),
        )
        self.assertEqual(answer, "Não 🚫")


if __name__ == "__main__":
    unittest.main()
