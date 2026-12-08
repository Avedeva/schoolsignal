import pytest

from edxso_discovery.ranking import (
    calculate_final_score,
    ecosystem_evidence_score,
    rank_profiles,
    validate_weights,
)


def profile(name: str, post_ids: list[str]) -> dict:
    return {
        "name": name,
        "profile_url": f"https://www.linkedin.com/in/{name.lower()}",
        "current_role": "Education advisor",
        "organization": "Example Org",
        "location": "Delhi",
        "headline": "School ecosystem professional",
        "about": "",
        "experience_summary": "",
        "post_ids": post_ids,
        "post_urls": [],
        "engagement_count": len(set(post_ids)),
    }


def analysis(
    semantic_similarity: float,
    *,
    matched: int,
    evidence: int,
) -> dict:
    return {
        "semantic_similarity": semantic_similarity,
        "strongest_categories": ["school_consultant_or_advisor"],
        "ecosystem_indicators": [f"indicator-{index}" for index in range(matched)],
        "evidence": [f"field-{index}" for index in range(evidence)],
        "matches": [{"matched": index < matched} for index in range(6)],
        "evidence_records": [
            {
                "evidence_id": f"ev-{index}",
                "run_id": "",
                "profile_key": "profile",
                "field_name": "current_role",
                "value": f"field-{index}",
                "provenance": "test",
                "verified": False,
                "source_ref": "",
            }
            for index in range(evidence)
        ],
    }


def test_weights_are_configurable_but_must_be_a_valid_partition() -> None:
    assert validate_weights(
        {
            "semantic_similarity": 0.6,
            "ecosystem_evidence": 0.2,
            "engagement_coverage": 0.2,
        }
    )["semantic_similarity"] == 0.6
    with pytest.raises(ValueError, match="sum to 1.0"):
        validate_weights(
            {
                "semantic_similarity": 0.5,
                "ecosystem_evidence": 0.5,
                "engagement_coverage": 0.5,
            }
        )
    with pytest.raises(ValueError, match="non-negative"):
        validate_weights(
            {
                "semantic_similarity": -0.1,
                "ecosystem_evidence": 0.6,
                "engagement_coverage": 0.5,
            }
        )


def test_ecosystem_evidence_requires_indicators_and_observed_fields() -> None:
    assert ecosystem_evidence_score(analysis(80, matched=3, evidence=4)) == 100.0
    assert ecosystem_evidence_score(analysis(80, matched=1, evidence=2)) == pytest.approx(
        16.67, abs=0.01
    )
    assert ecosystem_evidence_score(analysis(80, matched=0, evidence=4)) == 0.0


def test_final_score_applies_the_three_weighted_components() -> None:
    assert calculate_final_score(80, 50, 100) == 75.0
    assert calculate_final_score(
        80,
        50,
        100,
        weights={
            "semantic_similarity": 0.2,
            "ecosystem_evidence": 0.6,
            "engagement_coverage": 0.2,
        },
    ) == 66.0


def test_rank_profiles_sorts_and_explains_each_component() -> None:
    profiles = [profile("Lower", ["p1"]), profile("Higher", ["p1", "p2", "p3"])]
    analyses = [analysis(80, matched=1, evidence=2), analysis(90, matched=3, evidence=4)]

    ranked = rank_profiles(profiles, analyses)

    assert [row["name"] for row in ranked] == ["Higher", "Lower"]
    assert [row["rank"] for row in ranked] == [1, 2]
    assert ranked[0]["semantic_similarity"] == 90.0
    assert ranked[0]["ecosystem_evidence"] == 100.0
    assert ranked[0]["engagement_coverage"] == 100.0
    assert ranked[0]["evidence_quality"] == pytest.approx(73.33, abs=0.01)
    assert ranked[0]["final_score"] == 95.0
    assert "Final relevance score: 95.00/100" in ranked[0]["explanation"]
    assert "3 observed profile field(s)" not in ranked[0]["explanation"]
    assert "4 observed profile field(s)" in ranked[0]["explanation"]
    assert "3 distinct supplied post(s)" in ranked[0]["explanation"]
    assert ranked[0]["evidence_ids"] == ["ev-0", "ev-1", "ev-2", "ev-3"]


def test_rank_profiles_rejects_mismatched_inputs_and_handles_empty_evidence() -> None:
    with pytest.raises(ValueError, match="same length"):
        rank_profiles([profile("Only", [])], [])
    ranked = rank_profiles(
        [profile("Unknown", [])],
        [analysis(0, matched=0, evidence=0)],
    )
    assert ranked[0]["final_score"] == 0.0
    assert ranked[0]["ecosystem_evidence"] == 0.0
    assert ranked[0]["engagement_coverage"] == 0.0
    assert ranked[0]["evidence_quality"] == 20.0
    assert "none crossed the threshold" in ranked[0]["explanation"]
