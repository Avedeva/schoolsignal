import sys
import types

import pytest

from edxso_discovery.analysis import (
    SentenceTransformerEncoder,
    analyze_profiles,
    build_profile_text,
    cosine_similarity,
    profile_evidence_records,
    semantic_text_scores,
)


class KeywordEncoder:
    """Deterministic stand-in for Sentence Transformers in unit tests."""

    def encode(self, texts):
        rows = []
        for text in texts:
            text = text.lower()
            rows.append(
                [
                    float("consult" in text or "advisor" in text),
                    float("principal" in text or "headteacher" in text),
                    float("owner" in text or "director" in text),
                    float("trustee" in text or "board member" in text),
                    float("founder" in text or "entrepreneur" in text),
                    float("edtech" in text or "education technology" in text),
                    float("multiple schools" in text or "school network" in text),
                    float("multiple institutions" in text or "multiple schools" in text),
                    float("relationship" in text or "decision maker" in text),
                    float("k12" in text or "school" in text),
                    float("b2b" in text or "sales" in text),
                ]
            )
        return rows


def test_cosine_similarity_matches_the_vector_formula() -> None:
    assert cosine_similarity([1.0, 0.0], [1.0, 1.0]) == pytest.approx(1 / 2**0.5)
    assert cosine_similarity([0.0, 0.0], [1.0, 1.0]) == 0.0
    with pytest.raises(ValueError, match="same dimensionality"):
        cosine_similarity([1.0], [1.0, 2.0])


def test_profile_text_contains_observed_fields_only() -> None:
    text = build_profile_text(
        {
            "current_role": "School advisor",
            "organization": "Example Org",
            "location": "Delhi",
            "about": "",
        }
    )
    assert "Current role: School advisor" in text
    assert "Organization: Example Org" in text
    assert "Location: Delhi" in text
    assert "About:" not in text


def test_analyzer_returns_semantic_matches_and_explainable_evidence() -> None:
    profile = {
        "name": "Example Advisor",
        "profile_url": "https://www.linkedin.com/in/example-advisor",
        "current_role": "Education advisor",
        "organization": "Example Org",
        "location": "Delhi",
        "headline": "Supports multiple schools",
        "about": "",
        "experience_summary": "",
    }

    result = analyze_profiles([profile], encoder=KeywordEncoder(), threshold=0.5, top_k=3)
    assert len(result) == 1
    analysis = result[0]
    assert analysis["name"] == "Example Advisor"
    assert analysis["semantic_similarity"] > 50
    assert "school_consultant_or_advisor" in analysis["strongest_categories"]
    assert analysis["ecosystem_indicators"]
    assert len(analysis["matches"]) == 8
    assert analysis["matches"][0]["evidence"] == [
        "Current role: Education advisor",
        "Organization: Example Org",
        "Location: Delhi",
        "Headline: Supports multiple schools",
    ]
    assert "Observed evidence:" in analysis["explanation"]
    assert all(0 <= match["score"] <= 100 for match in analysis["matches"])
    assert analysis["evidence_records"]
    assert all(not record["verified"] for record in analysis["evidence_records"])
    assert all(record["field_name"] != "ecosystem_indicators" for record in analysis["evidence_records"])


def test_missing_profile_text_is_not_classified() -> None:
    result = analyze_profiles(
        [
            {
                "name": "Unknown",
                "profile_url": "",
                "current_role": "",
                "organization": "",
                "location": "",
                "headline": "",
                "about": "",
                "experience_summary": "",
            }
        ],
        encoder=KeywordEncoder(),
    )
    assert result[0]["semantic_similarity"] == 0.0
    assert result[0]["matches"] == []
    assert result[0]["ecosystem_indicators"] == []
    assert "No professional profile information" in result[0]["explanation"]


def test_evidence_ids_are_deterministic_and_grounded_in_fields() -> None:
    profile = {"current_role": "Education advisor", "about": "Supports schools"}
    first = profile_evidence_records(profile, profile_key="profile-1")
    second = profile_evidence_records(profile, profile_key="profile-1")
    assert first == second
    assert {record["field_name"] for record in first} == {"current_role", "about"}


def test_sentence_transformer_encoder_is_lazy() -> None:
    encoder = SentenceTransformerEncoder("test-model")
    assert encoder.model_name == "test-model"
    assert encoder._model is None


def test_semantic_text_scores_are_bounded_and_batch_encoded() -> None:
    scores = semantic_text_scores("K12 sales", ["K12 sales for schools", "cooking"], KeywordEncoder())
    assert scores[0] > scores[1]
    assert all(0 <= score <= 1 for score in scores)


def test_sentence_transformer_model_loading_failure_is_explicit(monkeypatch) -> None:
    class FailingSentenceTransformer:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("model download failed")

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        types.SimpleNamespace(SentenceTransformer=FailingSentenceTransformer),
    )
    with pytest.raises(RuntimeError, match="model download failed"):
        SentenceTransformerEncoder().encode(["test"])
