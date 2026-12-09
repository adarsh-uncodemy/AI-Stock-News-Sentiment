"""
Sentiment analysis service.

Uses a Hugging Face Transformers pipeline with a finance-domain model
(ProsusAI/finbert by default). Falls back to a lightweight lexicon-based
scorer when the model cannot be loaded so the app remains usable offline.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from app.core.config import get_settings
from app.services.cleaning import clean_article_text, truncate_for_model

logger = logging.getLogger(__name__)
settings = get_settings()

_pipeline = None
_model_name_loaded: Optional[str] = None
_model_failed = False


@dataclass
class SentimentPrediction:
    label: str
    positive: float
    neutral: float
    negative: float
    model_name: str
    analyzed_at: datetime


_POS = {
    "beat", "beats", "stronger", "growth", "profit", "profits", "surge", "surges",
    "rally", "rallies", "upgrade", "upgraded", "buy", "outperform", "record",
    "expansion", "partnership", "repurchase", "buyback", "optimistic", "confidence",
    "higher", "improved", "gain", "gains", "positive", "bullish", "breakthrough",
}
_NEG = {
    "scrutiny", "inquiry", "fine", "fines", "delay", "delays", "shortage",
    "shortages", "downgrade", "downgraded", "lawsuit", "probe", "miss", "misses",
    "weak", "weaker", "decline", "declines", "loss", "losses", "cut", "cuts",
    "bearish", "concern", "concerns", "risk", "risks", "negative", "sell",
    "investigation", "violation",
}


def _fallback_analyze(text: str) -> SentimentPrediction:
    tokens = set(re.findall(r"[a-z]+", (text or "").lower()))
    pos = len(tokens & _POS)
    neg = len(tokens & _NEG)
    total = pos + neg
    if total == 0:
        return SentimentPrediction(
            label="neutral", positive=0.15, neutral=0.70, negative=0.15,
            model_name="fallback-lexicon", analyzed_at=datetime.now(timezone.utc),
        )
    p = pos / total
    n = neg / total
    positive = 0.15 + 0.7 * p
    negative = 0.15 + 0.7 * n
    neutral = max(0.0, 1.0 - positive - negative)
    s = positive + neutral + negative
    positive, neutral, negative = positive / s, neutral / s, negative / s
    label = max(
        (("positive", positive), ("neutral", neutral), ("negative", negative)),
        key=lambda x: x[1],
    )[0]
    return SentimentPrediction(
        label=label, positive=positive, neutral=neutral, negative=negative,
        model_name="fallback-lexicon", analyzed_at=datetime.now(timezone.utc),
    )


def _load_pipeline():
    global _pipeline, _model_name_loaded, _model_failed
    if _model_failed or not settings.use_finbert:
        return None
    if _pipeline is not None and _model_name_loaded == settings.model_name:
        return _pipeline
    try:
        from transformers import pipeline as hf_pipeline
        logger.info("Loading sentiment model: %s", settings.model_name)
        _pipeline = hf_pipeline(
            "sentiment-analysis",
            model=settings.model_name,
            tokenizer=settings.model_name,
            top_k=None,
            truncation=True,
            max_length=512,
        )
        _model_name_loaded = settings.model_name
        logger.info("Model loaded successfully")
        return _pipeline
    except Exception as exc:
        logger.warning("Could not load model %s (%s). Using lexicon fallback.", settings.model_name, exc)
        _model_failed = True
        _pipeline = None
        return None


def _map_label(raw_label: str) -> str:
    label = (raw_label or "").strip().lower()
    if label in ("positive", "pos", "label_1"):
        return "positive"
    if label in ("negative", "neg", "label_0"):
        return "negative"
    return "neutral"


def analyze_text(text: str) -> SentimentPrediction:
    cleaned = truncate_for_model(clean_article_text(text))
    if not cleaned:
        return SentimentPrediction(
            label="neutral", positive=0.0, neutral=1.0, negative=0.0,
            model_name=settings.model_name, analyzed_at=datetime.now(timezone.utc),
        )
    pipe = _load_pipeline()
    if pipe is None:
        return _fallback_analyze(cleaned)
    try:
        outputs = pipe(cleaned)
        if outputs and isinstance(outputs[0], list):
            scores_list = outputs[0]
        else:
            scores_list = outputs
        score_map = {"positive": 0.0, "neutral": 0.0, "negative": 0.0}
        for item in scores_list:
            mapped = _map_label(item["label"])
            score_map[mapped] = float(item["score"])
        total = sum(score_map.values()) or 1.0
        for k in score_map:
            score_map[k] = score_map[k] / total
        best_label = max(score_map, key=score_map.get)
        return SentimentPrediction(
            label=best_label,
            positive=score_map["positive"],
            neutral=score_map["neutral"],
            negative=score_map["negative"],
            model_name=settings.model_name,
            analyzed_at=datetime.now(timezone.utc),
        )
    except Exception as exc:
        logger.exception("Inference failed, using fallback: %s", exc)
        return _fallback_analyze(cleaned)


def is_demo_mode() -> bool:
    return (settings.news_provider or "demo").lower() == "demo" or not settings.news_api_key
