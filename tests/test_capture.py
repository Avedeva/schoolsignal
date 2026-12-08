from edxso_discovery.capture import capture_commenters


def _commenter(post_id: str, profile_url: str, name: str = "Person") -> dict[str, str]:
    return {
        "post_id": post_id,
        "name": name,
        "profile_url": profile_url,
        "current_role": "Education advisor",
        "organization": "Example Org",
        "location": "Delhi",
        "headline": "School advisor",
        "about": "",
        "experience_summary": "",
    }


def test_capture_filters_selected_posts_and_reports_completeness() -> None:
    result = capture_commenters(
        [
            _commenter("p1", "linkedin.com/in/alice"),
            _commenter("p2", "linkedin.com/in/alice"),
            _commenter("unselected", "linkedin.com/in/other"),
            _commenter("p1", "", "Anonymous"),
        ],
        [
            {"post_id": "p1", "post_url": "https://www.linkedin.com/posts/p1"},
            {"post_id": "p2", "post_url": "https://www.linkedin.com/posts/p2"},
        ],
    )
    assert len(result.relationships) == 3
    assert len(result.profiles) == 2
    assert result.ledger["expected_relationships"] == 4
    assert result.ledger["captured_relationships"] == 3
    assert result.ledger["excluded_relationships"] == 1
    assert result.ledger["missing_profile_urls"] == 1
    assert result.ledger["coverage_pct"] == 75.0
    assert "does not establish" in result.ledger["notes"]


def test_capture_can_use_source_reported_expected_count() -> None:
    result = capture_commenters(
        [_commenter("p1", "linkedin.com/in/alice")],
        [{"post_id": "p1", "post_url": "https://www.linkedin.com/posts/p1"}],
        expected_relationships=10,
    )
    assert result.ledger["expected_relationships"] == 10
    assert result.ledger["coverage_pct"] == 10.0
