"""Commenter capture and source-coverage accounting."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .ingestion import validate_commenters
from .processing import deduplicate_commenters, normalize_commenters, normalize_text
from .schemas import CommenterRecord, CompletenessLedger, DeduplicatedCommenter


@dataclass(frozen=True)
class CaptureResult:
    """Selected relationship rows, deduplicated profiles, and coverage ledger."""

    relationships: list[CommenterRecord]
    profiles: list[DeduplicatedCommenter]
    ledger: CompletenessLedger


def capture_commenters(
    commenters: Sequence[Mapping[str, Any]],
    selected_posts: Sequence[Mapping[str, Any]],
    *,
    expected_relationships: int | None = None,
) -> CaptureResult:
    """Filter supplied relationships to selected posts and account for coverage.

    ``expected_relationships`` is source-reported when available. When omitted,
    it defaults to the number of supplied rows; the notes explicitly state that
    this is not proof of complete LinkedIn coverage.
    """

    normalized = normalize_commenters(validate_commenters(commenters))
    selected_post_ids = {
        normalize_text(post.get("post_id")) for post in selected_posts
    }
    relationships = [
        row for row in normalized if row["post_id"] in selected_post_ids
    ]
    expected = len(normalized) if expected_relationships is None else expected_relationships
    if expected < 0:
        raise ValueError("expected_relationships cannot be negative")
    if expected < len(relationships):
        raise ValueError("expected_relationships cannot be below captured relationships")
    missing_profile_urls = sum(not row["profile_url"] for row in relationships)
    coverage = 0.0 if expected == 0 else min(100.0, len(relationships) / expected * 100.0)
    ledger: CompletenessLedger = {
        "run_id": "",
        "expected_relationships": expected,
        "captured_relationships": len(relationships),
        "excluded_relationships": len(normalized) - len(relationships),
        "missing_profile_urls": missing_profile_urls,
        "coverage_pct": round(coverage, 2),
        "notes": (
            "Coverage describes supplied source rows after selected-post filtering; "
            "it does not establish that LinkedIn comments are complete."
        ),
    }
    return CaptureResult(
        relationships=relationships,
        profiles=deduplicate_commenters(relationships, selected_posts),
        ledger=ledger,
    )
