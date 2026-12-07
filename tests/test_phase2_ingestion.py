import json

import pytest

from edxso_discovery.ingestion import (
    DataValidationError,
    load_commenters,
    load_posts,
    validate_commenters,
    validate_posts,
)
from edxso_discovery.processing import (
    deduplicate_commenters,
    engagement_coverage,
    normalize_post_url,
    normalize_published_at,
    normalize_profile_url,
    normalize_posts,
    select_relevant_posts,
    selection_warning,
)


def test_load_csv_and_json_and_validate_schema(tmp_path) -> None:
    posts_csv = tmp_path / "posts.csv"
    posts_csv.write_text(
        "post_id,post_url,author_name,published_at,snippet,source_type\n"
        "p1,,Author,2026-12-01,K12 sales,authorised_import\n",
        encoding="utf-8",
    )
    commenters_json = tmp_path / "commenters.json"
    commenters_json.write_text(
        json.dumps(
            {
                "commenters": [
                    {
                        "post_id": "p1",
                        "name": "Person",
                        "profile_url": "https://www.linkedin.com/in/person/",
                        "current_role": "Advisor",
                        "organization": "Org",
                        "location": "Delhi",
                        "headline": "Advisor",
                        "about": "",
                        "experience_summary": "",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    assert load_posts(posts_csv)[0]["post_id"] == "p1"
    assert load_commenters(commenters_json)[0]["name"] == "Person"


def test_ingestion_rejects_empty_and_malformed_files(tmp_path) -> None:
    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("post_id,post_url\n", encoding="utf-8")
    with pytest.raises(DataValidationError, match="no records"):
        load_posts(empty_csv)

    malformed_json = tmp_path / "bad.json"
    malformed_json.write_text("{not-json", encoding="utf-8")
    with pytest.raises(DataValidationError, match="invalid JSON"):
        load_posts(malformed_json)

    empty_json = tmp_path / "empty.json"
    empty_json.write_text("[]", encoding="utf-8")
    with pytest.raises(DataValidationError, match="no records"):
        load_posts(empty_json)


def test_validation_rejects_missing_fields_and_blank_identifiers() -> None:
    with pytest.raises(DataValidationError, match="missing fields"):
        validate_posts([{"post_id": "p1"}])
    with pytest.raises(DataValidationError, match="blank name"):
        validate_commenters(
            [
                {
                    "post_id": "p1",
                    "name": "",
                    "profile_url": "",
                    "current_role": "",
                    "organization": "",
                    "location": "",
                    "headline": "",
                    "about": "",
                    "experience_summary": "",
                }
            ]
        )
    with pytest.raises(DataValidationError, match="duplicates post_id"):
        validate_posts(
            [
                {
                    "post_id": "p1",
                    "post_url": "",
                    "author_name": "",
                    "published_at": "2026-01-01",
                    "snippet": "",
                    "source_type": "import",
                },
                {
                    "post_id": "p1",
                    "post_url": "",
                    "author_name": "",
                    "published_at": "2026-01-02",
                    "snippet": "",
                    "source_type": "import",
                },
            ]
        )
    with pytest.raises(DataValidationError, match="Invalid published_at"):
        normalize_published_at("not-a-date")


def test_url_normalization_rejects_non_linkedin_and_removes_tracking() -> None:
    assert normalize_profile_url(" linkedin.com/in/Alice/?trk=abc ") == (
        "https://www.linkedin.com/in/alice"
    )
    assert normalize_profile_url("https://example.com/in/alice") == ""
    assert normalize_profile_url("https://www.linkedin.com/company/example") == ""
    assert normalize_post_url("linkedin.com/posts/ABC/?trk=feed") == (
        "https://www.linkedin.com/posts/abc"
    )


def test_post_selection_is_newest_first_and_warns_when_fewer_than_limit() -> None:
    posts = [
        {
            "post_id": "old",
            "post_url": "",
            "author_name": "",
            "published_at": "2026-01-01",
            "snippet": "K12 sales",
            "source_type": "authorised_import",
        },
        {
            "post_id": "new",
            "post_url": "",
            "author_name": "",
            "published_at": "2026-02-01",
            "snippet": "B2B K12 sales",
            "source_type": "authorised_import",
        },
        {
            "post_id": "irrelevant",
            "post_url": "",
            "author_name": "",
            "published_at": "2026-12-01",
            "snippet": "Cooking recipe",
            "source_type": "authorised_import",
        },
    ]

    selected = select_relevant_posts(posts, "K12 B2B Sales", limit=5)
    assert [post["post_id"] for post in selected] == ["new", "old"]
    assert selection_warning(len(selected), limit=5) is not None
    assert selection_warning(5, limit=5) is None


def test_normalization_and_deduplication_preserve_traceability() -> None:
    posts = [
        {
            "post_id": "p1",
            "post_url": "linkedin.com/posts/one",
            "author_name": "",
            "published_at": "2026-01-01",
            "snippet": "",
            "source_type": "authorised_import",
        },
        {
            "post_id": "p2",
            "post_url": "linkedin.com/posts/two",
            "author_name": "",
            "published_at": "2026-01-02",
            "snippet": "",
            "source_type": "authorised_import",
        },
    ]
    posts = normalize_posts(posts)
    commenters = [
        {
            "post_id": "p1",
            "name": "Alice",
            "profile_url": "linkedin.com/in/alice/?trk=x",
            "current_role": "",
            "organization": "",
            "location": "",
            "headline": "",
            "about": "",
            "experience_summary": "",
        },
        {
            "post_id": "p2",
            "name": "Alice",
            "profile_url": "https://www.linkedin.com/in/alice",
            "current_role": "School advisor",
            "organization": "Org",
            "location": "Delhi",
            "headline": "",
            "about": "",
            "experience_summary": "",
        },
        {
            "post_id": "p1",
            "name": "Alice",
            "profile_url": "https://www.linkedin.com/in/alice",
            "current_role": "School advisor",
            "organization": "Org",
            "location": "Delhi",
            "headline": "",
            "about": "",
            "experience_summary": "",
        },
    ]

    result = deduplicate_commenters(commenters, posts)
    assert len(result) == 1
    assert result[0]["profile_url"] == "https://www.linkedin.com/in/alice"
    assert result[0]["post_ids"] == ["p1", "p2"]
    assert result[0]["post_urls"] == [
        "https://www.linkedin.com/posts/one",
        "https://www.linkedin.com/posts/two",
    ]
    assert result[0]["engagement_count"] == 2
    assert result[0]["current_role"] == "School advisor"
    assert engagement_coverage(result[0]) == pytest.approx(2 / 3 * 100)


def test_missing_profile_urls_are_not_merged_by_name() -> None:
    base = {
        "name": "Unknown person",
        "profile_url": "",
        "current_role": "",
        "organization": "",
        "location": "",
        "headline": "",
        "about": "",
        "experience_summary": "",
    }
    result = deduplicate_commenters(
        [{**base, "post_id": "p1"}, {**base, "post_id": "p2"}]
    )
    assert len(result) == 2
