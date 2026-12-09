"""
News and article API routes.
"""

from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.db.models import Article, SentimentResult, Source
from app.db.session import get_db
from app.schemas.news import (
    AnalyzeRequest,
    AnalyzeResponse,
    ArticleOut,
    FetchRequest,
    FetchResponse,
    NewsListResponse,
    SentimentOut,
    SentimentScores,
    SourceOut,
)
from app.services.deduplication import content_hash
from app.services.news_provider import get_news_provider
from app.services.sentiment import analyze_text, is_demo_mode
from app.api.deps import get_current_user
from app.db.models import User

router = APIRouter(prefix="/api", tags=["news"])
settings = get_settings()


def _article_to_out(article: Article) -> ArticleOut:
    latest = article.sentiment_results[0] if article.sentiment_results else None
    sentiment = None
    if latest:
        sentiment = SentimentOut(
            label=latest.label,
            scores=SentimentScores(
                positive=latest.positive_score,
                neutral=latest.neutral_score,
                negative=latest.negative_score,
            ),
            model=latest.model_name,
            analyzed_at=latest.analyzed_at,
        )
    source_name = article.source.name if article.source else None
    return ArticleOut(
        id=article.id,
        ticker=article.ticker,
        title=article.title,
        source=source_name,
        published_at=article.published_at,
        url=article.url,
        description=article.description,
        sentiment=sentiment,
    )


@router.get("/news", response_model=NewsListResponse)
def list_news(
    ticker: Optional[str] = Query(None, max_length=16),
    sentiment: Optional[str] = Query(None, pattern="^(positive|neutral|negative)$"),
    source: Optional[str] = Query(None, max_length=128),
    from_date: Optional[datetime] = None,
    to_date: Optional[datetime] = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Search stored articles with optional filters and pagination."""
    conditions = []
    if ticker:
        conditions.append(Article.ticker == ticker.strip().upper())
    if from_date:
        conditions.append(Article.published_at >= from_date)
    if to_date:
        conditions.append(Article.published_at <= to_date)
    if source:
        conditions.append(Article.source.has(Source.name.ilike(f"%{source}%")))
    if sentiment:
        # EXISTS sub-query: no row duplication, so counts and paging stay correct
        conditions.append(Article.sentiment_results.any(SentimentResult.label == sentiment))

    total = db.execute(select(func.count(Article.id)).where(*conditions)).scalar() or 0

    q = (
        select(Article)
        .options(joinedload(Article.source), joinedload(Article.sentiment_results))
        .where(*conditions)
        .order_by(Article.published_at.desc().nullslast(), Article.id.desc())
    )
    offset = (page - 1) * page_size
    rows = db.execute(q.offset(offset).limit(page_size)).unique().scalars().all()
    items = [_article_to_out(a) for a in rows]
    return NewsListResponse(items=items, total=total, page=page, page_size=page_size)


@router.post("/news/fetch", response_model=FetchResponse)
async def fetch_news(
    body: FetchRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Fetch fresh articles for a ticker from the configured provider,
    deduplicate, run sentiment analysis and persist results.
    """
    provider = get_news_provider()
    errors: list[str] = []
    fetched = 0
    skipped = 0

    try:
        raw_articles = await provider.fetch(
            ticker=body.ticker,
            from_date=body.from_date,
            to_date=body.to_date,
            max_articles=min(body.max_articles, settings.max_articles_per_fetch),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    for raw in raw_articles:
        # Deduplicate by URL
        existing = db.execute(
            select(Article).where(Article.url == raw.url)
        ).scalar_one_or_none()
        if existing:
            skipped += 1
            continue

        # Resolve or create source
        source = db.execute(
            select(Source).where(Source.name == raw.source_name)
        ).scalar_one_or_none()
        if not source:
            source = Source(name=raw.source_name, domain=None, provider_key=settings.news_provider)
            db.add(source)
            db.flush()

        article = Article(
            source_id=source.id,
            title=raw.title,
            url=raw.url,
            published_at=raw.published_at,
            description=raw.description,
            content=raw.content,
            ticker=raw.ticker,
            content_hash=content_hash(raw.title, raw.description),
        )
        db.add(article)
        db.flush()

        # Run sentiment
        text_for_model = raw.title
        if raw.description:
            text_for_model = f"{raw.title}. {raw.description}"
        try:
            pred = analyze_text(text_for_model)
            result = SentimentResult(
                article_id=article.id,
                model_name=pred.model_name,
                label=pred.label,
                positive_score=pred.positive,
                neutral_score=pred.neutral,
                negative_score=pred.negative,
                analyzed_at=pred.analyzed_at,
            )
            db.add(result)
            fetched += 1
        except Exception as exc:
            errors.append(f"Sentiment failed for '{raw.title[:60]}': {exc}")
            # Still keep the article even if sentiment failed
            fetched += 1

    db.commit()
    return FetchResponse(fetched=fetched, skipped_duplicates=skipped, errors=errors)


@router.post("/sentiment/analyze", response_model=AnalyzeResponse)
def analyze_sentiment(body: AnalyzeRequest, db: Session = Depends(get_db)):
    """Analyze a free-text string or an existing article by id."""
    if body.article_id is not None:
        article = db.get(Article, body.article_id)
        if not article:
            raise HTTPException(status_code=404, detail="Article not found")
        text = article.title
        if article.description:
            text = f"{article.title}. {article.description}"
    elif body.text:
        text = body.text
    else:
        raise HTTPException(status_code=400, detail="Provide either article_id or text")

    try:
        pred = analyze_text(text)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    # Optionally persist if we have an article
    if body.article_id is not None:
        result = SentimentResult(
            article_id=body.article_id,
            model_name=pred.model_name,
            label=pred.label,
            positive_score=pred.positive,
            neutral_score=pred.neutral,
            negative_score=pred.negative,
            analyzed_at=pred.analyzed_at,
        )
        db.add(result)
        db.commit()

    return AnalyzeResponse(
        label=pred.label,
        scores=SentimentScores(
            positive=pred.positive,
            neutral=pred.neutral,
            negative=pred.negative,
        ),
        model=pred.model_name,
        analyzed_at=pred.analyzed_at,
    )


@router.get("/articles/{article_id}", response_model=ArticleOut)
def get_article(article_id: int, db: Session = Depends(get_db)):
    article = (
        db.execute(
            select(Article)
            .options(joinedload(Article.source), joinedload(Article.sentiment_results))
            .where(Article.id == article_id)
        )
        .unique()
        .scalar_one_or_none()
    )
    if not article:
        raise HTTPException(status_code=404, detail="Article not found")
    return _article_to_out(article)


@router.get("/sources", response_model=list[SourceOut])
def list_sources(db: Session = Depends(get_db)):
    rows = db.execute(select(Source).order_by(Source.name)).scalars().all()
    return [SourceOut.model_validate(r) for r in rows]


@router.get("/export.csv")
def export_csv(
    ticker: Optional[str] = None,
    sentiment: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Export filtered article metadata + sentiment as CSV."""
    import csv
    import io

    q = (
        select(Article)
        .options(joinedload(Article.source), joinedload(Article.sentiment_results))
        .order_by(Article.published_at.desc().nullslast())
    )
    if ticker:
        q = q.where(Article.ticker == ticker.strip().upper())
    rows = db.execute(q).unique().scalars().all()

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "id",
            "ticker",
            "title",
            "source",
            "published_at",
            "url",
            "label",
            "positive",
            "neutral",
            "negative",
            "model",
        ]
    )
    for a in rows:
        latest = a.sentiment_results[0] if a.sentiment_results else None
        if sentiment and (not latest or latest.label != sentiment):
            continue
        writer.writerow(
            [
                a.id,
                a.ticker or "",
                a.title,
                a.source.name if a.source else "",
                a.published_at.isoformat() if a.published_at else "",
                a.url,
                latest.label if latest else "",
                f"{latest.positive_score:.4f}" if latest else "",
                f"{latest.neutral_score:.4f}" if latest else "",
                f"{latest.negative_score:.4f}" if latest else "",
                latest.model_name if latest else "",
            ]
        )
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sentiment_export.csv"},
    )
