import unittest
from unittest.mock import patch

from app import extract_author, parse_feed


class ParseFeedTests(unittest.TestCase):
    def test_populates_headline_and_story_id_without_image(self):
        xml = """<?xml version="1.0"?>
        <rss><channel><item>
            <title>Sample headline</title>
            <link>https://www.thehindu.com/news/national/sample/article12345678.ece</link>
            <pubDate>Thu, 24 Dec 2026 08:27:54 +0000</pubDate>
        </item></channel></rss>"""

        with patch("app.get_author", return_value="Lavpreet Kaur"):
            story = parse_feed(xml, "India")[0]
        article = story["articles"][0]

        self.assertEqual(story["headline"], "Sample headline")
        self.assertEqual(article["title"], "Sample headline")
        self.assertEqual(article["author"], "Lavpreet Kaur")
        self.assertEqual(article["story_id"], "12345678")
        self.assertEqual(article["image_url"], "")

    def test_extracts_author_from_json_ld(self):
        html = """<script type="application/ld+json">
        {"@type":"NewsArticle","author":[{"@type":"Person","name":"Lavpreet Kaur"}]}
        </script>"""

        self.assertEqual(extract_author(html), "Lavpreet Kaur")


if __name__ == "__main__":
    unittest.main()
