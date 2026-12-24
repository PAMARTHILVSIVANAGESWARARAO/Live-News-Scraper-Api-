import os
import re
import time
from datetime import timedelta, timezone
from email.utils import parsedate_to_datetime

import requests
from bs4 import BeautifulSoup
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE = "https://www.thehindu.com/"
FEEDS = {
    "India": "news/national",
    "World": "news/international",
    "Business": "business",
    "Technology": "sci-tech/technology",
    "Entertainment": "entertainment",
    "Sports": "sport",
    "Science": "sci-tech/science",
    "Health": "sci-tech/health",
}
IST = timezone(timedelta(hours=5, minutes=30))
CACHE_SECONDS = 300

app = Flask(__name__)
origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
CORS(app, resources={r"/api/*": {"origins": origins}})
cache = {}  # category -> (time fetched, stories)


def text(item, tag):
    node = item.find(tag)
    return node.get_text(strip=True) if node else ""


def parse_feed(xml, category):
    stories = []
    for item in BeautifulSoup(xml, "xml").find_all("item"):
        date = text(item, "pubDate")
        media = item.find("content", url=True)
        title, link = text(item, "title"), text(item, "link")
        number = re.search(r"article(\d+)\.ece", link)
        stories.append({"headline": title, "articles": [{
            "category": category,
            "title": title,
            "publisher": "The Hindu",
            "author": text(item, "author") or text(item, "creator"),
            "published_ist": parsedate_to_datetime(date).astimezone(IST).isoformat() if date else "",
            "url": link,
            "image_url": media["url"] if media else "",
            "source_icon": BASE + "favicon.ico",
            "story_id": number.group(1) if number else link,
        }]})
    if not stories:
        raise ValueError("No articles in feed")
    return stories


def get_news(category):
    saved = cache.get(category)
    if saved and time.time() - saved[0] < CACHE_SECONDS:
        return saved[1]
    try:
        response = requests.get(f"{BASE}{FEEDS[category]}/feeder/default.rss",
                                headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        response.raise_for_status()
        stories = parse_feed(response.content, category)
    except (requests.RequestException, ValueError):
        if saved:
            return saved[1]
        raise
    cache[category] = (time.time(), stories)
    return stories


@app.get("/")
def health():
    return jsonify(status="ok")


@app.get("/api/categories")
def categories():
    return jsonify(list(FEEDS))


@app.get("/api/news/<category>")
def news(category):
    name = next((c for c in FEEDS if c.lower() == category.lower()), None)
    if name is None:
        return jsonify(error="Unknown category", available=list(FEEDS)), 404
    try:
        stories = get_news(name)
    except (requests.RequestException, ValueError) as error:
        app.logger.warning("%s failed: %s", name, error)
        return jsonify(error="Could not fetch news, try again later"), 502

    query = request.args.get("q", "").lower()
    if query:
        stories = [s for s in stories if query in s["articles"][0]["title"].lower()]
    return jsonify(category=name, total=len(stories), stories=stories)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))