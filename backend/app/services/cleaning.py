"""
Conservative text cleaning for news headlines and descriptions.
Preserves negation words and financial terminology that matter for sentiment.
"""

import re
import unicodedata


def normalize_whitespace(text: str) -> str:
    """Collapse runs of whitespace and strip leading/trailing space."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def normalize_unicode(text: str) -> str:
    """Normalize Unicode to NFC form so equivalent characters compare equal."""
    if not text:
        return ""
    return unicodedata.normalize("NFC", text)


def clean_article_text(text: str | None) -> str:
    """
    Apply a light cleaning pipeline suitable for sentiment models.
    Does NOT remove stop-words, punctuation or negation terms.
    """
    if not text:
        return ""
    cleaned = normalize_unicode(text)
    cleaned = normalize_whitespace(cleaned)
    # Remove control characters that can break tokenizers
    cleaned = "".join(ch for ch in cleaned if unicodedata.category(ch)[0] != "C" or ch in "\n\t")
    return cleaned.strip()


def truncate_for_model(text: str, max_chars: int = 1500) -> str:
    """
    Truncate to a safe character budget before sending to the model.
    Prefer keeping the beginning of the text (headline + lead).
    """
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 3].rsplit(" ", 1)[0] + "..."
