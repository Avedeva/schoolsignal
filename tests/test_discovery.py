import pytest

from edxso_discovery.analysis import OfflineDemoEncoder
from edxso_discovery.discovery import discover_posts
from edxso_discovery.ingestion import DataValidationError
from edxso_discovery.manual import manual_post_records


def _post(post_id: str, snippet: str, published_at: str) -> dict[str, str]:
    return {
        "post_id": post_id,
        "post_url": f"https://www.linkedin.com/posts/{post_id}",
        "author_name": "Author",
        "published_at": published_at,
        "snippet": snippet,
        "source_type": "authorised_import",
    }


def test_discovery_uses_semantic_encoder_and_returns_auditable_score() -> None:
    selected, warning = discover_posts(
        "K12 B2B Sales",
        [
            _post("relevant", "K12 B2B Sales for school networks", "2026-12-01"),
            _post("irrelevant", "A recipe for lunch", "2026-12-02"),
        ],
        encoder=OfflineDemoEncoder(),
    )
    assert [post["post_id"] for post in selected] == ["relevant"]
    assert selected[0]["relevance_score"] > 0
    assert warning is not None


def test_manual_url_lane_requires_metadata_and_never_fetches() -> None:
    rows = manual_post_records(
        [
            {
                "post_url": "https://www.linkedin.com/posts/supplied-post/?trk=feed",
                "published_at": "2026-12-01",
                "author_name": "Supplied author",
                "snippet": "K12 B2B Sales",
            }
        ]
    )
    assert rows[0]["post_id"].startswith("manual-")
    assert rows[0]["post_url"] == "https://www.linkedin.com/posts/supplied-post"
    assert rows[0]["source_type"] == "manual_url"

    with pytest.raises(DataValidationError, match="requires a supplied published_at"):
        manual_post_records([{"post_url": "linkedin.com/posts/no-date"}])


def test_manual_url_lane_rejects_duplicate_urls() -> None:
    entries = [
        {"post_url": "linkedin.com/posts/one", "published_at": "2026-12-01"},
        {"post_url": "https://www.linkedin.com/posts/one/?trk=x", "published_at": "2026-12-02"},
    ]
    with pytest.raises(DataValidationError, match="duplicates post_url"):
        manual_post_records(entries)
