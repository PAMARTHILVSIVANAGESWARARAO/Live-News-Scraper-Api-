import csv
import json
import time
from datetime import datetime, timedelta, timezone

import requests
from bs4 import BeautifulSoup

from urls import URLS

IST = timezone(timedelta(hours=5, minutes=30))
HEADERS = {"User-Agent": "Mozilla/5.0"}
FIELDS = ["category", "title", "publisher", "author", "published_ist",
          "url", "image_url", "source_icon", "story_id"]


def get(data, *path):
    """Safely read nested lists: returns None if any step is missing."""
    for i in path:
        if not isinstance(data, list) or i >= len(data):
            return None
        data = data[i]
    return data


def load_news_data(html):
    """Google News ships the articles as JSON inside a <script> tag."""
    for script in BeautifulSoup(html, "lxml").find_all("script"):
        text = script.string or ""
        if text.startswith("AF_initDataCallback") and '"gtsres"' in text:
            start = text.index("data:") + len("data:")
            end = text.rindex(", sideChannel")
            return json.loads(text[start:end])
    raise ValueError("News data not found (consent/captcha page or new layout)")


def find_articles(node):
    """Walk the nested lists and yield every list shaped like an article."""
    if not isinstance(node, list):
        return
    title, link = get(node, 2), get(node, 6)
    if (isinstance(title, str) and isinstance(link, str)
            and link.startswith("http") and isinstance(get(node, 1), list)):
        yield node
    for child in node:
        yield from find_articles(child)


def to_rows(nodes, category):
    rows = {}
    for a in nodes:
        ts = get(a, 4, 0)
        authors = [get(x, 0) for x in (get(a, 51) or [])]
        rows[get(a, 6)] = {
            "category": category,
            "title": get(a, 2),
            "publisher": get(a, 10, 2),
            "author": ", ".join(x for x in authors if x),
            "published_ist": datetime.fromtimestamp(ts, IST).isoformat() if ts else "",
            "url": get(a, 6),
            "image_url": get(a, 8, 0, 13),
            "source_icon": get(a, 10, 3, 0),
            "story_id": get(a, 42, 0, 4),
        }
    return list(rows.values())


def parse(html, category):
    """Flat list of every article on the page."""
    return to_rows(find_articles(load_news_data(html)), category)


def parse_stories(html, category):
    """Articles grouped the way Google News shows them."""
    data = load_news_data(html)
    stories, seen = [], set()

    def add(headline, nodes):
        articles = [a for a in to_rows(nodes, category) if a["url"] not in seen]
        seen.update(a["url"] for a in articles)
        if articles:
            stories.append({"headline": headline, "articles": articles})

    for item in get(data, 1, 0, 0, 0) or []:
        add(get(item, 3, 8), find_articles(item))
    for node in find_articles(data):  # anything outside the story blocks
        add(None, [node])
    return stories


def main():
    all_rows = []
    for category, link in URLS.items():
        try:
            response = requests.get(link, headers=HEADERS, timeout=20)
            response.raise_for_status()
            rows = parse(response.text, category)
            print(f"{category}: {len(rows)} articles")
            all_rows.extend(rows)
        except (requests.RequestException, ValueError) as error:
            print(f"{category}: failed - {error}")
        time.sleep(2)  # be polite between requests

    with open("news.csv", "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(all_rows)
    print(f"Saved {len(all_rows)} rows to news.csv")


if __name__ == "__main__":
    main()