import unittest
from unittest.mock import Mock

from src.hero_wiki import (
    HeroWikiClient,
    HeroWikiLookupError,
    WikiHero,
    is_hero_identification_question,
    load_local_hero_roster,
)


class HeroWikiClientTests(unittest.TestCase):
    def test_detects_hero_identity_questions_without_mistaking_bot_identity(self):
        for question in (
            "Quem é Marcel?",
            "Quem foi Marcel?",
            "Fale sobre Marcel",
            "Me conta sobre Marcel",
            "Who is Marcel?",
        ):
            with self.subTest(question=question):
                self.assertTrue(is_hero_identification_question(question))

        for question in (
            "Quem é você?",
            "Quem é o Imperium AI?",
            "Como posso falar com você?",
        ):
            with self.subTest(question=question):
                self.assertFalse(is_hero_identification_question(question))

    def test_reads_all_hero_rows_and_resolves_one_typo(self):
        client = HeroWikiClient()
        client._request_api = Mock(
            return_value={
                "parse": {
                    "text": {
                        "*": """
                        <table id="tpt-1"><tbody>
                          <tr><th>Hero</th></tr>
                          <tr><td><a href="/wiki/Miya" title="Miya"><img></a></td></tr>
                          <tr><td><a href="/wiki/Johnson" title="Johnson"><img></a></td></tr>
                        </tbody></table>
                        """
                    }
                }
            }
        )

        heroes = client.list_heroes()
        self.assertEqual(
            heroes[:2],
            (
                WikiHero("Miya", "Miya", "09/09/2016"),
                WikiHero("Johnson", "Johnson", "2016"),
            ),
        )
        self.assertEqual(len(heroes), 133)
        self.assertEqual(client.find_hero("buffs do Johnsson"), heroes[1])
        self.assertIn(
            "Heróis reconhecidos no catálogo (133)",
            client.format_hero_list(),
        )

    def test_local_roster_recognizes_all_supplied_names_when_wiki_is_unavailable(self):
        local_heroes = load_local_hero_roster()
        self.assertEqual(len(local_heroes), 133)
        self.assertEqual(local_heroes[131], WikiHero("Marcel", "Marcel", "11/03/2026"))
        self.assertEqual(local_heroes[132], WikiHero("Hirara", "Hirara", "17/06/2026"))

        client = HeroWikiClient()
        client._request_api = Mock(
            side_effect=HeroWikiLookupError("offline")
        )
        heroes = client.list_heroes()

        self.assertEqual(len(heroes), 133)
        self.assertEqual(client.find_hero("Quem é Marcel?"), local_heroes[131])
        self.assertEqual(client.find_hero("Quem é Hirara?"), local_heroes[132])
        client._request_api.assert_called_once()

    def test_fetches_and_caches_a_short_hero_introduction(self):
        client = HeroWikiClient()
        client._request_api = Mock(
            return_value={
                "parse": {
                    "text": {
                        "*": (
                            "<p>Marcel is a fighter who protects his allies "
                            "with a mechanical shield.<sup>[1]</sup></p>"
                            "<p>He uses a powerful barrier.</p>"
                            "<h2>Skills</h2><p>Not part of the introduction.</p>"
                        )
                    }
                }
            }
        )

        first = client.get_hero_summary(WikiHero("Marcel", "Marcel"))
        second = client.get_hero_summary(WikiHero("Marcel", "Marcel"))

        self.assertIn("Marcel is a fighter", first)
        self.assertIn("He uses a powerful barrier", first)
        self.assertNotIn("[1]", first)
        self.assertNotIn("Not part of the introduction", first)
        self.assertEqual(second, first)
        client._request_api.assert_called_once()

    def test_extracts_only_published_team_and_skill_guide_sections(self):
        client = HeroWikiClient()
        client._request_api = Mock(
            return_value={
                "parse": {
                    "text": {
                        "*": """
                        <h2><span class="mw-headline">Tactics</span></h2>
                        <p>Use Skill 1 to slow, then follow with the ultimate.</p>
                        <h3><span class="mw-headline">Tips for Different Lanes</span></h3>
                        <p>Hold the ultimate until the target is controlled.</p>
                        <h3><span class="mw-headline">Must team-up</span></h3>
                        <p>Works well with <a>Atlas</a> for area control.</p>
                        <h2><span class="mw-headline">Counters</span></h2>
                        <p>Do not include this unrelated section.</p>
                        """
                    }
                }
            }
        )

        combo = client.get_combo_info(WikiHero("Masha", "Masha"))
        self.assertIn("Atlas", combo.team_up)
        self.assertIn("Skill 1", combo.skill_tactics)
        self.assertNotIn("unrelated", combo.skill_tactics)

    def test_missing_guide_returns_empty_combo_data(self):
        client = HeroWikiClient()
        client._request_api = Mock(return_value={"error": {"code": "missingtitle"}})

        combo = client.get_combo_info(WikiHero("New Hero", "New_Hero"))
        self.assertEqual(combo.team_up, "")
        self.assertEqual(combo.skill_tactics, "")


if __name__ == "__main__":
    unittest.main()
