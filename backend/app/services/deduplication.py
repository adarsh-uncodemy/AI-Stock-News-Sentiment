"""
Deduplication helpers.
We treat two articles as the same when they share a canonical URL
or an identical content hash of the cleaned title+description.
"""

import hashlib
from urllib.parse import urlparse, urlunparse


def canonical_url(url: str) -> str:
    """
    Produce a stable form of a URL for uniqueness checks.
    Strips common tracking query parameters and fragments.
    """
    if not url:
        return ""
    parsed = urlparse(url.strip())
    # Drop fragment and most tracking query params
    netloc = parsed.netloc.lower()
    path = parsed.path.rstrip("/") or "/"
    # Keep only essential query keys if needed later; for now drop all
    return urlunparse((parsed.scheme.lower(), netloc, path, "", "", ""))


def content_hash(title: str, description: str | None = None) -> str:
    """SHA-256 hash of cleaned title + description for near-duplicate detection."""
    payload = (title or "").strip().lower()
    if description:
        payload += "||" + description.strip().lower()
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
