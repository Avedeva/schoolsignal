"""Lawful post discovery over records already supplied to the application."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from .analysis import SentenceTransformerEncoder, semantic_text_scores
from .config import POST_LIMIT
from .ingestion import validate_posts
from .processing import normalize_posts, select_posts_by_scores, selection_warning
from .schemas import PostRecord


def discover_posts(
    phrase: str,
    posts: Sequence[Mapping[str, Any]],
    *,
    encoder: Any | None = None,
    limit: int = POST_LIMIT,
) -> tuple[list[PostRecord], str | None]:
    """Select recent semantically relevant posts from supplied records only.

    This function intentionally has no HTTP client. A source adapter or manual
    submission must provide the records before discovery begins.
    """

    normalized = normalize_posts(validate_posts(posts))
    analysis_encoder = encoder if encoder is not None else SentenceTransformerEncoder()
    scores = semantic_text_scores(
        phrase,
        [post["snippet"] for post in normalized],
        analysis_encoder,
    )
    selected = select_posts_by_scores(normalized, scores, limit=limit)
    return selected, selection_warning(len(selected), limit=limit)
