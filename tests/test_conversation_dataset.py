import unittest
from collections import Counter

from data.gerar_conversas import (
    build_categorized_dialogues,
    build_dialogues,
    normalize_question,
)


class ConversationDatasetTests(unittest.TestCase):
    def test_builds_over_ten_thousand_unique_dialogues_across_eight_categories(self):
        categorized = build_categorized_dialogues()
        category_counts = Counter(category for category, _, _ in categorized)
        self.assertEqual(len(category_counts), 8)
        self.assertEqual(set(category_counts.values()), {900})

        dialogues = build_dialogues()
        questions = [
            normalize_question(dialogue.splitlines()[0].removeprefix("Jogador: "))
            for dialogue in dialogues
        ]
        self.assertGreaterEqual(len(dialogues), 10000)
        self.assertEqual(len(questions), len(set(questions)))


if __name__ == "__main__":
    unittest.main()
