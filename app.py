import os
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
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


def author_name(value):
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        return author_name(value.get("name", ""))
    if isinstance(value, list):
        return ", ".join(name for name in (author_name(item) for item in value) if name)
    return ""


def extract_author(html):
    page = BeautifulSoup(html, "html.parser")
    for script in page.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or script.get_text())
        except json.JSONDecodeError:
            continue
        pending = data if isinstance(data, list) else [data]
        while pending:
            item = pending.pop()
            if isinstance(item, dict):
                author = author_name(item.get("author"))
                if author:
                    return author
                pending.extend(item.values())
            elif isinstance(item, list):
                pending.extend(item)

    meta = page.find("meta", attrs={"property": "article:author"}) or page.find(
        "meta", attrs={"name": "author"}
    )
    return meta.get("content", "").strip() if meta else ""


def get_author(url):
    try:
        response = requests.get(
            url, headers={"User-Agent": "Mozilla/5.0"}, timeout=8
        )
        response.raise_for_status()
    except requests.RequestException as error:
        app.logger.warning("Could not fetch author for %s: %s", url, error)
        return ""
    return extract_author(response.content)


def parse_feed(xml, category):
    stories = []
    entries = []
    for item in BeautifulSoup(xml, "xml").find_all("item"):
        link = text(item, "link")
        entries.append({
            "title": text(item, "title"),
            "link": link,
            "date": text(item, "pubDate"),
            "media": item.find("content", url=True),
            "author": text(item, "author") or text(item, "creator"),
        })

    with ThreadPoolExecutor(max_workers=8) as executor:
        pending = {
            executor.submit(get_author, entry["link"]): entry
            for entry in entries if not entry["author"] and entry["link"]
        }
        for future, entry in pending.items():
            entry["author"] = future.result()

    for entry in entries:
        title, link = entry["title"], entry["link"]
        number = re.search(r"article(\d+)\.ece", link)
        stories.append({"headline": title, "articles": [{
            "category": category,
            "title": title,
            "publisher": "The Hindu",
            "author": entry["author"],
            "published_ist": parsedate_to_datetime(entry["date"]).astimezone(IST).isoformat() if entry["date"] else "",
            "url": link,
            "image_url": entry["media"]["url"] if entry["media"] else "",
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