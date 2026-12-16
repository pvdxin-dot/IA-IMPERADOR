import unittest
from unittest.mock import patch

from src.dialogue_methods import (
    COMPLIMENT_CATEGORY_REPLIES,
    INSULT_FOLLOWUPS,
    INSULT_STRATEGY_OPENERS,
    PRAISE_FOLLOWUPS,
    PRAISE_STRATEGY_OPENERS,
    DialogueMethodLibrary,
)
from src.retrieval import normalize_text


class DialogueMethodLibraryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = DialogueMethodLibrary()

    def test_loads_all_method_cards_and_keeps_their_ids_and_fields(self):
        self.assertEqual(len(self.library.methods), 4000)
        self.assertEqual(
            len({method.identifier for method in self.library.methods}),
            4000,
        )
        self.assertEqual(
            len({normalize_text(method.category) for method in self.library.methods}),
            40,
        )
        self.assertEqual(
            len([method for method in self.library.methods if method.identifier.startswith("R")]),
            2000,
        )
        self.assertEqual(
            len([method for method in self.library.methods if method.identifier.startswith("E")]),
            2000,
        )
        self.assertEqual(
            len(self.library.methods_for("Respostas a elogios", "R")),
            100,
        )
        self.assertEqual(
            len(self.library.methods_for("Respostas a insultos", "R")),
            100,
        )
        self.assertEqual(
            len(self.library.methods_for("Inteligência", "E")),
            100,
        )

    def test_last_record_does_not_take_the_following_section_header(self):
        last_reaction = next(
            method for method in self.library.methods if method.identifier == "R2000"
        )
        first_compliment = next(
            method for method in self.library.methods if method.identifier == "E0001"
        )
        last_compliment = next(
            method for method in self.library.methods if method.identifier == "E2000"
        )
        self.assertEqual(last_reaction.category, "Humor espontâneo")
        self.assertEqual(first_compliment.category, "Inteligência")
        self.assertEqual(
            last_compliment.category,
            "Elogios discretos e espontâneos",
        )

    def test_each_praise_strategy_selects_its_safe_conversational_reply(self):
        methods = self.library.methods_for("Respostas a elogios", "R")
        for strategy, opener in PRAISE_STRATEGY_OPENERS.items():
            method = next(
                item for item in methods
                if normalize_text(item.objective) == strategy
            )
            with self.subTest(strategy=strategy):
                with patch(
                    "src.dialogue_methods.random.choice",
                    side_effect=[method, PRAISE_FOLLOWUPS[0]],
                ):
                    self.assertEqual(
                        self.library.respond_to_praise(),
                        f"{opener} {PRAISE_FOLLOWUPS[0]}",
                    )

    def test_each_insult_strategy_stays_respectful_and_non_escalatory(self):
        methods = self.library.methods_for("Respostas a insultos", "R")
        for strategy, opener in INSULT_STRATEGY_OPENERS.items():
            method = next(
                item for item in methods
                if normalize_text(item.objective) == strategy
            )
            with self.subTest(strategy=strategy):
                with patch(
                    "src.dialogue_methods.random.choice",
                    side_effect=[method, INSULT_FOLLOWUPS[0]],
                ):
                    self.assertEqual(
                        self.library.respond_to_insult(),
                        f"Não gosto de xingamentos. {opener} "
                        f"{INSULT_FOLLOWUPS[0]}",
                    )

    def test_praise_and_insult_replies_have_at_least_fifty_combinations(self):
        praise_combinations = {
            f"{opener} {followup}"
            for opener in PRAISE_STRATEGY_OPENERS.values()
            for followup in PRAISE_FOLLOWUPS
        }
        insult_combinations = {
            f"Não gosto de xingamentos. {opener} {followup}"
            for opener in INSULT_STRATEGY_OPENERS.values()
            for followup in INSULT_FOLLOWUPS
        }
        self.assertGreaterEqual(len(praise_combinations), 50)
        self.assertGreaterEqual(len(insult_combinations), 50)

    def test_compliments_select_a_respectful_category_and_handle_appearance(self):
        creativity = self.library.methods_for("Criatividade", "E")[0]
        with patch("src.dialogue_methods.random.choice", return_value=creativity):
            self.assertEqual(
                self.library.compliment_user("Me elogie sobre criatividade"),
                COMPLIMENT_CATEGORY_REPLIES["criatividade"],
            )

        appearance = self.library.methods_for("Aparência (com respeito)", "E")[0]
        with patch("src.dialogue_methods.random.choice", return_value=appearance):
            answer = self.library.compliment_user(
                "Me dê um elogio sobre minha aparência"
            )
        self.assertIn("Não consigo avaliar sua aparência por texto", answer)


if __name__ == "__main__":
    unittest.main()
