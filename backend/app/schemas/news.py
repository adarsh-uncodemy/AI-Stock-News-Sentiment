"""
Pydantic request / response schemas used by the API.
These define the public contract and provide automatic validation + OpenAPI docs.
"""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, HttpUrl, field_validator


class SentimentScores(BaseModel):
    positive: float = Field(..., ge=0.0, le=1.0)
    neutral: float = Field(..., ge=0.0, le=1.0)
    negative: float = Field(..., ge=0.0, le=1.0)


class SentimentOut(BaseModel):
    label: str
    scores: SentimentScores
    model: str
    analyzed_at: Optional[datetime] = None


class ArticleOut(BaseModel):
    id: int
    ticker: Optional[str] = None
    title: str
    source: Optional[str] = None
    published_at: Optional[datetime] = None
    url: str
    description: Optional[str] = None
    sentiment: Optional[SentimentOut] = None

    model_config = {"from_attributes": True}


class NewsListResponse(BaseModel):
    items: list[ArticleOut]
    total: int
    page: int
    page_size: int


class FetchRequest(BaseModel):
    ticker: str = Field(..., min_length=1, max_length=16)
    from_date: Optional[datetime] = None
    to_date: Optional[datetime] = None
    max_articles: int = Field(default=20, ge=1, le=50)

    @field_validator("ticker")
    @classmethod
    def normalize_ticker(cls, v: str) -> str:
        return v.strip().upper()


class FetchResponse(BaseModel):
    fetched: int
    skipped_duplicates: int
    errors: list[str] = []


class AnalyzeRequest(BaseModel):
    article_id: Optional[int] = None
    text: Optional[str] = Field(default=None, max_length=4000)

    @field_validator("text")
    @classmethod
    def text_or_article(cls, v: Optional[str], info) -> Optional[str]:
        return v


class AnalyzeResponse(BaseModel):
    label: str
    scores: SentimentScores
    model: str
    analyzed_at: datetime


class DistributionItem(BaseModel):
    label: str
    count: int
    percentage: float


class TrendPoint(BaseModel):
    date: str
    positive: int
    neutral: int
    negative: int


class DashboardSummary(BaseModel):
    total: int
    distribution: list[DistributionItem]
    trend: list[TrendPoint]
    last_updated: Optional[datetime] = None
    demo_mode: bool = False


class SourceOut(BaseModel):
    id: int
    name: str
    domain: Optional[str] = None
    provider_key: Optional[str] = None

    model_config = {"from_attributes": True}


class HealthResponse(BaseModel):
    status: str
    demo_mode: bool
    model_name: str
