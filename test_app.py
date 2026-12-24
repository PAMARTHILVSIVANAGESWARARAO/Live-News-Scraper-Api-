import unittest

from app import parse_feed


class ParseFeedTests(unittest.TestCase):
    def test_populates_headline_and_story_id_without_image(self):
        xml = """<?xml version="1.0"?>
        <rss><channel><item>
            <title>Sample headline</title>
            <link>https://www.thehindu.com/news/national/sample/article12345678.ece</link>
            <pubDate>Thu, 24 Dec 2026 08:27:54 +0000</pubDate>
        </item></channel></rss>"""

        story = parse_feed(xml, "India")[0]
        article = story["articles"][0]

        self.assertEqual(story["headline"], "Sample headline")
        self.assertEqual(article["title"], "Sample headline")
        self.assertEqual(article["story_id"], "12345678")
        self.assertEqual(article["image_url"], "")


if __name__ == "__main__":
    unittest.main()
