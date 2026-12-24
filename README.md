* [ ] 

# News API

A Flask backend that scrapes Google News (India, English) and returns stories as JSON. Bring your own UI.

## Project files

```
app.py            API routes, CORS, caching
scraper.py        Fetches and parses Google News
urls.py           Category name -> Google News topic URL (your file)
requirements.txt  Dependencies
```

<img src="./thumbnail.png" alt="Thumbnail"/>

## Run locally

Requires Python 3.

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

The API runs at `http://localhost:5000`.

## Endpoints

| Method | Path                           | Description                                          |
| ------ | ------------------------------ | ---------------------------------------------------- |
| GET    | `/api/categories`            | List of category names                               |
| GET    | `/api/news/<category>`       | All stories in a category (name is case-insensitive) |
| GET    | `/api/news/<category>?q=fog` | Stories matching a headline, title or publisher      |

### Response

```json
{
  "category": "India",
  "total": 1,
  "stories": [
    {
      "headline": "Story heading, or null",
      "articles": [
        {
          "category": "India",
          "title": "Article title",
          "publisher": "Publisher name",
          "author": "",
          "published_ist": "2026-12-24T08:27:54+05:30",
          "url": "https://publisher.example/article",
          "image_url": "https://publisher.example/photo.jpg",
          "source_icon": "https://publisher.example/icon.png",
          "story_id": "channel_story_360:..."
        }
      ]
    }
  ]
}
```

`total` counts articles, not stories. The first article in each story is the lead. `headline`, `image_url`, `source_icon` and `story_id` can be `null`; `author` and `published_ist` can be empty.

### Errors

| Status | Meaning                                                           |
| ------ | ----------------------------------------------------------------- |
| 404    | Unknown category (the response lists valid ones)                  |
| 502    | Google News could not be fetched or parsed, and nothing is cached |

## Use it from your UI

```javascript
const API = "http://localhost:5000"; // your deployed URL in production

const res = await fetch(`${API}/api/news/india`);
if (!res.ok) throw new Error((await res.json()).error);
const { stories } = await res.json();
```

## Configuration

| Variable            | Default  | Purpose                                                                                        |
| ------------------- | -------- | ---------------------------------------------------------------------------------------------- |
| `ALLOWED_ORIGINS` | `*`    | Comma-separated UI addresses allowed by CORS, e.g. `https://myapp.com,http://localhost:3000` |
| `PORT`            | `5000` | Port for `python app.py`                                                                     |

CORS only limits browsers. It does not stop scripts from calling your API.

## Deploy (example: Render)

1. Push the four project files to a GitHub repository.
2. In Render, create a **Web Service** from that repository.
3. Build command: `pip install -r requirements.txt`
4. Start command: `gunicorn app:app`
5. Add the `ALLOWED_ORIGINS` environment variable with your UI's address (no trailing slash).
6. Test `https://<your-service>/api/categories`, then `/api/news/india`.

`gunicorn` does not run on Windows. To serve from a Windows machine, use `waitress`.

## Limitations

- Results are cached in memory for 5 minutes, per server process. A restart clears the cache.
- If a refresh fails, older cached data is returned.
- The scraper relies on Google's undocumented page layout, which can change.
- Google may block or show a consent page to cloud servers. If `/api/news/...` returns 502 only after deployment, check the server logs.
- Check Google's and publishers' terms before public or commercial use.
