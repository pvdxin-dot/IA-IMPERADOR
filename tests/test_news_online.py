import unittest
from unittest.mock import Mock, patch

from src import chat
from src.news_online import (
    MAX_HEADLINES,
    TERRA_GENTE_URL,
    TerraNewsClient,
    TerraNewsLookupError,
    _TerraHeadlinesParser,
)


NEWS_HTML = """
<a href="/diversao/gente/celebridade-a,abc.html">
  <h3>Artista anuncia novo projeto &amp; fala sobre carreira</h3>
</a>
<h3>
  <a href="https://www.terra.com.br/diversao/gente/celebridade-b,def.html">
    Cantor comenta novidades
  </a>
</h3>
<a href="/diversao/gente/celebridade-a,abc.html">
  <h3>Manchete repetida</h3>
</a>
<a href="/diversao/gente/">
  <h3>Categoria, não uma matéria</h3>
</a>
<a href="https://example.com/diversao/gente/fora.html">
  <h3>Link externo</h3>
</a>
<a href="/diversao/videos/video.html">
  <h3>Conteúdo fora da seção Gente</h3>
</a>
"""


class TerraNewsClientTests(unittest.TestCase):
    def test_parser_keeps_only_headlined_articles_from_terra_gente(self):
        parser = _TerraHeadlinesParser()
        parser.feed(NEWS_HTML)

        self.assertEqual(len(parser.headlines), 3)
        self.assertEqual(
            parser.headlines[0].title,
            "Artista anuncia novo projeto & fala sobre carreira",
        )
        self.assertEqual(
            parser.headlines[0].url,
            "https://www.terra.com.br/diversao/gente/celebridade-a,abc.html",
        )
        self.assertEqual(
            parser.headlines[1].title,
            "Cantor comenta novidades",
        )

    def test_client_formats_and_caches_recent_headlines(self):
        client = TerraNewsClient()
        with patch.object(client, "_fetch_html", return_value=NEWS_HTML) as fetch:
            answer = client.answer()
            repeated_answer = client.answer()

        self.assertIn("Artista anuncia novo projeto", answer)
        self.assertIn("https://www.terra.com.br/diversao/gente/celebridade-b,def.html", answer)
        self.assertEqual(answer, repeated_answer)
        fetch.assert_called_once()

    def test_client_reports_empty_or_invalid_headlines(self):
        client = TerraNewsClient()
        with patch.object(client, "_fetch_html", return_value="<html></html>"):
            with self.assertRaises(TerraNewsLookupError):
                client.answer()

    def test_client_limits_results_to_five_headlines(self):
        links = "".join(
            f'<a href="/diversao/gente/story-{index}.html">'
            f"<h3>Manchete {index}</h3></a>"
            for index in range(MAX_HEADLINES + 2)
        )
        client = TerraNewsClient()
        with patch.object(client, "_fetch_html", return_value=links):
            answer = client.answer()

        self.assertIn("Manchete 4", answer)
        self.assertNotIn("Manchete 5", answer)

    def test_chat_fetches_headlines_for_news_questions(self):
        news_client = Mock()
        news_client.answer.return_value = "Manchetes atuais."

        answer = chat.answer_question(
            "Quais são as notícias de famosos?",
            None,
            None,
            None,
            None,
            news_client=news_client,
        )

        self.assertEqual(answer, "Manchetes atuais.")
        news_client.answer.assert_called_once_with()

    def test_presence_question_uses_promotional_links_without_fetching_headlines(self):
        news_client = Mock()
        answer = chat.answer_question(
            "A IA está dentro das notícias?",
            None,
            None,
            None,
            None,
            news_client=news_client,
        )

        self.assertIn(TERRA_GENTE_URL, answer)
        self.assertIn(chat.NEWS_CHANNEL_URL, answer)
        news_client.answer.assert_not_called()

    def test_chat_surfaces_news_fetch_errors_and_offers_the_page(self):
        news_client = Mock()
        news_client.answer.side_effect = TerraNewsLookupError("timeout")
        answer = chat.answer_question(
            "Quais são as notícias?",
            None,
            None,
            None,
            None,
            news_client=news_client,
        )

        self.assertIn("Não consegui consultar", answer)
        self.assertIn("timeout", answer)
        self.assertIn(TERRA_GENTE_URL, answer)


if __name__ == "__main__":
    unittest.main()
