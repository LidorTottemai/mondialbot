from __future__ import annotations

import html
import logging
import re
from urllib.parse import quote_plus

import feedparser
import requests

logger = logging.getLogger(__name__)


def _clean_text(text: str) -> str:
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _fetch_rss(query: str, max_items: int = 5) -> list:
    encoded = quote_plus(query)
    url = (
        f"https://news.google.com/rss/search"
        f"?q={encoded}&hl=en-US&gl=US&ceid=US:en"
    )
    try:
        resp = requests.get(
            url,
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0 (compatible; MondialBot/1.0)"},
        )
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        items = []
        for entry in feed.entries[:max_items]:
            title = _clean_text(entry.get("title", ""))
            if title:
                items.append(title)
        return items
    except Exception as e:
        logger.warning(f"News fetch failed for '{query}': {e}")
        return []


def fetch_team_news(team_name: str) -> list:
    return _fetch_rss(f"{team_name} World Cup 2026", max_items=5)


def fetch_match_news(home_team: str, away_team: str) -> list:
    return _fetch_rss(f"{home_team} vs {away_team} World Cup 2026", max_items=3)
