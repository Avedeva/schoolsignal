import csv
from pathlib import Path

from edxso_discovery.config import SCORE_WEIGHTS, TARGET_CATEGORIES
from edxso_discovery.schemas import COMMENTER_FIELDS, POST_FIELDS


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def read_fixture(filename: str) -> tuple[list[str], list[dict[str, str]]]:
    path = PROJECT_ROOT / "data" / "fixtures" / filename
    with path.open(encoding="utf-8", newline="") as fixture_file:
        reader = csv.DictReader(fixture_file)
        return reader.fieldnames or [], list(reader)


def test_post_fixture_matches_schema_and_is_labeled_synthetic() -> None:
    headers, rows = read_fixture("demo_posts.csv")

    assert tuple(headers) == POST_FIELDS
    assert len(rows) == 5
    assert {row["source_type"] for row in rows} == {"synthetic_fixture"}
    assert all(row["post_url"].startswith("https://example.com/posts/") for row in rows)
    assert all(row["author_name"].startswith("DEMO AUTHOR") for row in rows)


def test_commenter_fixture_preserves_synthetic_relationships_without_profiles() -> None:
    headers, rows = read_fixture("demo_commenters.csv")

    assert tuple(headers) == COMMENTER_FIELDS
    assert len(rows) == 11
    assert len({row["fixture_id"] for row in rows}) == 6
    assert all(row["profile_url"].startswith("https://example.com/profiles/") for row in rows)
    assert any(row["current_role"] == "Former school principal" for row in rows)
    assert any(not row["current_role"] for row in rows)


def test_ranking_weights_and_target_categories_are_configured() -> None:
    assert sum(SCORE_WEIGHTS.values()) == 1.0
    assert len(TARGET_CATEGORIES) == 8
