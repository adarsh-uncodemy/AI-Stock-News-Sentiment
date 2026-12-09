"""
Dashboard summary endpoint – aggregates sentiment counts and time-series data.
"""

from collections import defaultdict
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.db.models import Article, SentimentResult
from app.db.session import get_db
from app.schemas.news import (
    DashboardSummary,
    DistributionItem,
    TrendPoint,
)
from app.services.sentiment import is_demo_mode
from app.api.deps import get_current_user
from app.db.models import User

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary)
def dashboard_summary(
    ticker: Optional[str] = Query(None, max_length=16),
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Return sentiment distribution and daily trend for the current filters.
    All numbers are computed from the filtered dataset – never hard-coded.
    """
    q = (
        select(Article)
        .options(joinedload(Article.sentiment_results))
        .order_by(Article.published_at.asc().nullslast())
    )
    if ticker:
        q = q.where(Article.ticker == ticker.strip().upper())
    if from_date:
        q = q.where(Article.published_at >= from_date)
    if to_date:
        q = q.where(Article.published_at <= to_date)

    articles = db.execute(q).unique().scalars().all()

    counts = {"positive": 0, "neutral": 0, "negative": 0}
    trend_map: dict[str, dict[str, int]] = defaultdict(
        lambda: {"positive": 0, "neutral": 0, "negative": 0}
    )
    last_updated: Optional[datetime] = None

    for article in articles:
        latest = article.sentiment_results[0] if article.sentiment_results else None
        if not latest:
            continue
        label = latest.label
        if label in counts:
            counts[label] += 1
        if article.published_at:
            day = article.published_at.date().isoformat()
            if label in trend_map[day]:
                trend_map[day][label] += 1
        if last_updated is None or (latest.analyzed_at and latest.analyzed_at > last_updated):
            last_updated = latest.analyzed_at

    total = sum(counts.values())
    distribution = []
    for label in ("positive", "neutral", "negative"):
        pct = (counts[label] / total * 100.0) if total else 0.0
        distribution.append(
            DistributionItem(label=label, count=counts[label], percentage=round(pct, 1))
        )

    trend = [
        TrendPoint(
            date=day,
            positive=vals["positive"],
            neutral=vals["neutral"],
            negative=vals["negative"],
        )
        for day, vals in sorted(trend_map.items())
    ]

    return DashboardSummary(
        total=total,
        distribution=distribution,
        trend=trend,
        last_updated=last_updated,
        demo_mode=is_demo_mode(),
    )
