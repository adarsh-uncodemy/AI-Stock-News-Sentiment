"""
News provider adapter layer.

- DemoProvider: deterministic sample articles (no network, no key required)
- NewsAPIProvider: real adapter for NewsAPI.org (requires NEWS_API_KEY)
- RSSProvider: simple RSS feed adapter (no key)

The rest of the application only talks to the abstract interface so providers
can be swapped without touching routes or the database layer.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx

from app.core.config import get_settings
from app.services.cleaning import clean_article_text
from app.services.deduplication import canonical_url, content_hash

logger = logging.getLogger(__name__)
settings = get_settings()


@dataclass
class RawArticle:
    title: str
    url: str
    source_name: str
    published_at: Optional[datetime]
    description: Optional[str]
    content: Optional[str]
    ticker: Optional[str]


class NewsProvider(ABC):
    @abstractmethod
    async def fetch(
        self,
        ticker: str,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        max_articles: int = 20,
    ) -> list[RawArticle]:
        ...


class DemoProvider(NewsProvider):
    """
    Deterministic sample data so the whole app works without credentials.
    Articles are fixed; only the requested ticker is injected into the titles.
    """

    _SAMPLES = [
        {
            "title": "{ticker} reports stronger-than-expected quarterly results",
            "source": "Demo Wire",
            "days_ago": 1,
            "description": "The company posted higher revenue and improved margins, beating analyst estimates.",
            "sentiment_hint": "positive",
        },
        {
            "title": "Analysts remain divided on {ticker} valuation after mixed guidance",
            "source": "Demo Research",
            "days_ago": 2,
            "description": "Some raise targets while others cite competitive pressure and macro uncertainty.",
            "sentiment_hint": "neutral",
        },
        {
            "title": "{ticker} faces regulatory scrutiny over data practices",
            "source": "Demo News",
            "days_ago": 3,
            "description": "Regulators opened an inquiry that could lead to fines or operational changes.",
            "sentiment_hint": "negative",
        },
        {
            "title": "{ticker} expands partnership with major cloud provider",
            "source": "Demo Wire",
            "days_ago": 4,
            "description": "The multi-year deal is expected to accelerate product development and distribution.",
            "sentiment_hint": "positive",
        },
        {
            "title": "Market reaction muted as {ticker} holds investor day",
            "source": "Demo Markets",
            "days_ago": 5,
            "description": "Management reiterated long-term targets without announcing major new initiatives.",
            "sentiment_hint": "neutral",
        },
        {
            "title": "Supply-chain delays weigh on near-term outlook for {ticker}",
            "source": "Demo News",
            "days_ago": 6,
            "description": "Component shortages are expected to constrain shipments for the next two quarters.",
            "sentiment_hint": "negative",
        },
        {
            "title": "{ticker} announces share-repurchase authorization",
            "source": "Demo Wire",
            "days_ago": 7,
            "description": "The board approved a multi-billion-dollar buyback program reflecting confidence in cash flow.",
            "sentiment_hint": "positive",
        },
        {
            "title": "Short interest in {ticker} edges higher amid sector rotation",
            "source": "Demo Markets",
            "days_ago": 8,
            "description": "Traders increased short positions as investors rotated toward value names.",
            "sentiment_hint": "negative",
        },
    ]

    async def fetch(
        self,
        ticker: str,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        max_articles: int = 20,
    ) -> list[RawArticle]:
        now = datetime.now(timezone.utc)
        results: list[RawArticle] = []
        for i, sample in enumerate(self._SAMPLES[:max_articles]):
            published = now - timedelta(days=sample["days_ago"])
            if from_date and published < from_date:
                continue
            if to_date and published > to_date:
                continue
            title = sample["title"].format(ticker=ticker.upper())
            desc = sample["description"]
            url = f"https://demo.example.com/{ticker.lower()}/article-{i+1}"
            results.append(
                RawArticle(
                    title=clean_article_text(title),
                    url=canonical_url(url),
                    source_name=sample["source"],
                    published_at=published,
                    description=clean_article_text(desc),
                    content=None,
                    ticker=ticker.upper(),
                )
            )
        return results


class NewsAPIProvider(NewsProvider):
    """
    Adapter for https://newsapi.org (requires a free or paid API key).
    Respects rate limits by using a short timeout and returning clear errors.
    """

    BASE_URL = "https://newsapi.org/v2/everything"

    def __init__(self, api_key: str):
        self.api_key = api_key

    async def fetch(
        self,
        ticker: str,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        max_articles: int = 20,
    ) -> list[RawArticle]:
        params = {
            "q": ticker,
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": min(max_articles, 50),
            "apiKey": self.api_key,
        }
        if from_date:
            params["from"] = from_date.strftime("%Y-%m-%dT%H:%M:%S")
        if to_date:
            params["to"] = to_date.strftime("%Y-%m-%dT%H:%M:%S")

        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            try:
                resp = await client.get(self.BASE_URL, params=params)
                if resp.status_code == 429:
                    raise RuntimeError("NewsAPI rate limit reached. Try again later or switch to demo mode.")
                if resp.status_code in (401, 403):
                    raise RuntimeError("NewsAPI authentication failed. Check NEWS_API_KEY.")
                resp.raise_for_status()
                data = resp.json()
            except httpx.TimeoutException:
                raise RuntimeError("NewsAPI request timed out.")
            except httpx.HTTPError as exc:
                raise RuntimeError(f"NewsAPI HTTP error: {exc}") from exc

        articles: list[RawArticle] = []
        for item in data.get("articles", []):
            title = clean_article_text(item.get("title") or "")
            if not title or title.lower() == "[removed]":
                continue
            url = canonical_url(item.get("url") or "")
            if not url:
                continue
            published_raw = item.get("publishedAt")
            published_at = None
            if published_raw:
                try:
                    published_at = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
                except ValueError:
                    published_at = None
            articles.append(
                RawArticle(
                    title=title,
                    url=url,
                    source_name=(item.get("source") or {}).get("name") or "Unknown",
                    published_at=published_at,
                    description=clean_article_text(item.get("description")),
                    content=clean_article_text(item.get("content")),
                    ticker=ticker.upper(),
                )
            )
        return articles


class RSSProvider(NewsProvider):
    """Minimal RSS adapter. Pass a feed URL that already filters by ticker if possible."""

    def __init__(self, feed_url: str):
        self.feed_url = feed_url

    async def fetch(
        self,
        ticker: str,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
        max_articles: int = 20,
    ) -> list[RawArticle]:
        import feedparser  # optional dependency

        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as client:
            resp = await client.get(self.feed_url)
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)

        results: list[RawArticle] = []
        for entry in feed.entries[:max_articles]:
            title = clean_article_text(getattr(entry, "title", ""))
            link = canonical_url(getattr(entry, "link", ""))
            if not title or not link:
                continue
            published_at = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                published_at = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
            results.append(
                RawArticle(
                    title=title,
                    url=link,
                    source_name=feed.feed.get("title", "RSS Feed"),
                    published_at=published_at,
                    description=clean_article_text(getattr(entry, "summary", None)),
                    content=None,
                    ticker=ticker.upper(),
                )
            )
        return results


def get_news_provider() -> NewsProvider:
    """Factory that returns the configured provider instance."""
    provider = (settings.news_provider or "demo").lower().strip()
    if provider == "demo" or not settings.news_api_key:
        logger.info("Using DemoProvider (no external credentials required)")
        return DemoProvider()
    if provider == "newsapi":
        if not settings.news_api_key:
            logger.warning("NEWS_API_KEY missing – falling back to DemoProvider")
            return DemoProvider()
        return NewsAPIProvider(settings.news_api_key)
    if provider == "rss":
        # In a real deployment you would pass a concrete feed URL via config
        raise NotImplementedError("Set a concrete RSS feed URL in configuration before using RSSProvider")
    logger.warning("Unknown NEWS_PROVIDER=%s – falling back to DemoProvider", provider)
    return DemoProvider()
