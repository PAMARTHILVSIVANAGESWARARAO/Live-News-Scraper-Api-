import time

import requests
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from scraper import HEADERS, parse_stories
from urls import URLS

app = Flask(__name__)
# Any website may call /api/*. In production, list your frontend's URL instead of "*".
CORS(app, resources={r"/api/*": {"origins": "*"}})

CACHE_SECONDS = 300
cache = {}  # category -> (time fetched, stories)


def get_news(category):
    """Return cached articles, scraping again once they are 5 minutes old."""
    saved = cache.get(category)
    if saved and time.time() - saved[0] < CACHE_SECONDS:
        return saved[1]
    try:
        response = requests.get(URLS[category], headers=HEADERS, timeout=20)
        response.raise_for_status()
        stories = parse_stories(response.text, category)
    except (requests.RequestException, ValueError):
        if saved:  # serve older data rather than failing
            return saved[1]
        raise
    cache[category] = (time.time(), stories)
    return stories


@app.get("/")
def home():
    return jsonify({"message" : "api Working Successfully"})

@app.get("/health")
def health():
    return jsonify({"message" : "api is Healthy"})


@app.get("/api/categories")
def categories():
    return jsonify(list(URLS))


@app.get("/api/news/<category>")
def news(category):
    name = next((c for c in URLS if c.lower() == category.lower()), None)
    if name is None:
        return jsonify(error="Unknown category", available=list(URLS)), 404

    try:
        stories = get_news(name)
    except (requests.RequestException, ValueError) as error:
        app.logger.warning("%s failed: %s", name, error)
        return jsonify(error="Could not fetch news, try again later"), 502

    # optional: ?q=fog searches headlines, titles and publishers
    query = request.args.get("q", "").lower()
    if query:
        stories = [s for s in stories if query in " ".join(
            [s["headline"] or ""] +
            [f'{a["title"]} {a["publisher"]}' for a in s["articles"]]).lower()]

    total = sum(len(s["articles"]) for s in stories)
    return jsonify(category=name, total=total, stories=stories)


if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)