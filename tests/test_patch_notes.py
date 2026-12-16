import unittest
from unittest.mock import patch

from src.patch_notes_online import (
    HeroPatchChange,
    PatchNotesClient,
    PatchUpdate,
)


INDEX_HTML = """
<a href="/patch-notes/original/2.2.23">Latest live patch</a>
<a href="/patch-notes/advanced/2.3.40">Advance Server patch</a>
<a href="/patch-notes/original/2.2.16a">Previous live patch</a>
"""
ADJUST_INDEX_HTML = """
<a href="/patch-notes/original/2.2.23">Latest live patch</a>
<a href="/patch-notes/original/2.2.16">Older live patch</a>
"""
LATEST_PATCH_HTML = """
<html><head><title>MLBB Patch 2.2.23 Notes</title></head><body>
Original Server November 11, 2026
<h2>Hero Changes</h2>
<h3><span>1</span><span>Buffs</span></h3>
<h3><a href="/heroes/xavier">Xavier</a></h3><p>Concise test change.</p>
<h3><span>1</span><span>Nerfs</span></h3>
<h3><a href="/heroes/johnson">Johnson</a></h3><p>Another test change.</p>
</body></html>
"""
OLDER_PATCH_HTML = """
<html><head><title>MLBB Patch 2.2.16a Notes</title></head><body>
Original Server October 14, 2026
<h2>Hero Changes</h2>
<h3><span>1</span><span>Buffs</span></h3>
<h3><a href="/heroes/marcel">Marcel</a></h3><p>Concise older change.</p>
</body></html>
"""
ADJUST_PATCH_HTML = """
<html><head><title>MLBB Patch 2.2.16 Notes</title></head><body>
Original Server September 16, 2026
<h2>Hero Changes</h2>
<h3><span>1</span><span>Adjusts</span></h3>
<h3><a href="/heroes/marcel">Marcel</a></h3><p>Concise test adjustment.</p>
</body></html>
"""


class PatchNotesClientTests(unittest.TestCase):
    def test_lists_buffs_and_nerfs_from_latest_live_patch(self):
        client = PatchNotesClient()
        with patch.object(
            client,
            "_fetch_html",
            side_effect=[INDEX_HTML, LATEST_PATCH_HTML],
        ):
            answer = client.answer("Quais buffs e nerfs atuais?")

        self.assertIn("Patch 2.2.23", answer)
        self.assertIn("Buffs: Xavier", answer)
        self.assertIn("Nerfs: Johnson", answer)
        self.assertNotIn("http", answer)

    def test_finds_recent_hero_change_with_one_typo(self):
        client = PatchNotesClient()
        with patch.object(
            client,
            "_fetch_html",
            side_effect=[
                INDEX_HTML,
                LATEST_PATCH_HTML,
                OLDER_PATCH_HTML,
            ],
        ):
            answer = client.answer("Buffs do Marcell?")

        self.assertIn("Marcel recebeu buff", answer)
        self.assertIn("Patch 2.2.16a", answer)
        self.assertNotIn("http", answer)

    def test_filters_out_advance_server_when_querying_live_patch(self):
        client = PatchNotesClient()
        with patch.object(
            client,
            "_fetch_html",
            side_effect=[INDEX_HTML, LATEST_PATCH_HTML],
        ):
            answer = client.answer("Quais buffs atuais?")

        self.assertIn("Patch 2.2.23", answer)
        self.assertNotIn("2.3.40", answer)

    def test_does_not_call_an_adjustment_a_buff(self):
        client = PatchNotesClient()
        with patch.object(
            client,
            "_fetch_html",
            side_effect=[
                ADJUST_INDEX_HTML,
                LATEST_PATCH_HTML,
                ADJUST_PATCH_HTML,
            ],
        ):
            answer = client.answer("Buffs do Marcel")

        self.assertIn("Não encontrei um buff para Marcel", answer)
        self.assertIn("foi um ajuste", answer)

    def test_includes_change_details_version_and_date(self):
        client = PatchNotesClient()
        with patch.object(client, "_fetch_html", return_value=LATEST_PATCH_HTML):
            patch_data = client._get_patch(
                "https://mlbbhub.com/patch-notes/original/2.2.23"
            )

        xavier = next(
            change for change in patch_data.changes if change.name == "Xavier"
        )
        self.assertEqual(patch_data.version, "2.2.23")
        self.assertEqual(patch_data.date, "November 11, 2026")
        self.assertIn("Concise test change.", xavier.details)

    def test_combined_hero_history_includes_latest_buff_and_nerf_dates(self):
        client = PatchNotesClient()
        with (
            patch.object(
                client,
                "_get_patch_urls",
                return_value=("latest", "older"),
            ),
            patch.object(
                client,
                "_get_patch",
                side_effect=(
                    PatchUpdate(
                        "2.2.23",
                        "November 11, 2026",
                        (HeroPatchChange("Masha", "nerf", "Reduced damage."),),
                    ),
                    PatchUpdate(
                        "2.2.16",
                        "September 16, 2026",
                        (HeroPatchChange("Masha", "buff", "Increased defense."),),
                    ),
                ),
            ),
        ):
            answer = client.answer("Buffs e nerfs da Masha")

        self.assertIn("nerf — Reduced damage. (Patch 2.2.23, November 11, 2026)", answer)
        self.assertIn("buff — Increased defense. (Patch 2.2.16, September 16, 2026)", answer)

    def test_history_explicitly_marks_a_missing_change_category(self):
        answer = PatchNotesClient._format_hero_history(
            "Masha",
            (
                (
                    HeroPatchChange("Masha", "buff", "Increased defense."),
                    PatchUpdate("2.2.23", "November 11, 2026", ()),
                ),
            ),
        )
        self.assertIn("buff — Increased defense.", answer)
        self.assertIn("nerf: não encontrado", answer)


if __name__ == "__main__":
    unittest.main()
