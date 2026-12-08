"""Manual post URL lane; it stores user-supplied metadata without fetching URLs."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from typing import Any

from .ingestion import DataValidationError
from .processing import normalize_post_url, normalize_published_at, normalize_text
from .schemas import PostRecord


def manual_post_records(entries: Sequence[Mapping[str, Any]]) -> list[PostRecord]:
    """Build post records from user-supplied URL and metadata rows.

    The lane requires a supplied publication date so the application never
    invents recency. It never dereferences, previews, or scrapes the URL.
    """

    if not entries:
        raise DataValidationError("manual URL lane requires at least one supplied row")
    seen_urls: set[str] = set()
    records: list[PostRecord] = []
    for index, entry in enumerate(entries, start=1):
        if not isinstance(entry, Mapping):
            raise DataValidationError(f"manual row {index} must be an object")
        url = normalize_post_url(entry.get("post_url"))
        if not url:
            raise DataValidationError(f"manual row {index} has an invalid LinkedIn post URL")
        if url in seen_urls:
            raise DataValidationError(f"manual row {index} duplicates post_url {url!r}")
        seen_urls.add(url)
        raw_date = normalize_text(entry.get("published_at"))
        if not raw_date:
            raise DataValidationError(
                f"manual row {index} requires a supplied published_at value"
            )
        post_id = normalize_text(entry.get("post_id")) or (
            "manual-" + sha256(url.encode("utf-8")).hexdigest()[:16]
        )
        records.append(
            {
                "post_id": post_id,
                "post_url": url,
                "author_name": normalize_text(entry.get("author_name")),
                "published_at": normalize_published_at(raw_date),
                "snippet": normalize_text(entry.get("snippet")),
                "source_type": "manual_url",
            }
        )
    return records
