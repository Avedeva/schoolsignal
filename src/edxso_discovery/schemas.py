"""Typed row shapes for source imports and traceable results."""

from __future__ import annotations

from typing import NotRequired, TypedDict


class PostRecord(TypedDict):
    """One post supplied by an authorised or explicitly synthetic source."""

    post_id: str
    post_url: str
    author_name: str
    published_at: str
    snippet: str
    source_type: str
    relevance_score: NotRequired[float]


class CommenterRecord(TypedDict):
    """One supplied commenter-to-post relationship; unknown fields stay blank."""

    post_id: str
    name: str
    profile_url: str
    current_role: str
    organization: str
    location: str
    headline: str
    about: str
    experience_summary: str
    fixture_id: NotRequired[str]


class DeduplicatedCommenter(TypedDict):
    """A profile-level view with the original post relationships retained."""

    name: str
    profile_url: str
    current_role: str
    organization: str
    location: str
    headline: str
    about: str
    experience_summary: str
    post_ids: list[str]
    post_urls: list[str]
    engagement_count: int


class CategoryMatch(TypedDict):
    """Semantic evidence for one configured school-ecosystem category."""

    category_key: str
    category_label: str
    cosine_similarity: float
    score: float
    matched: bool
    evidence: list[str]


class EvidenceRecord(TypedDict):
    """Observed evidence kept separate from model-inferred labels."""

    evidence_id: str
    run_id: str
    profile_key: str
    field_name: str
    value: str
    provenance: str
    verified: bool
    source_ref: str


class ProfileAnalysis(TypedDict):
    """Explainable semantic classification for one deduplicated profile."""

    name: str
    profile_url: str
    profile_text: str
    semantic_similarity: float
    strongest_categories: list[str]
    ecosystem_indicators: list[str]
    matches: list[CategoryMatch]
    evidence: list[str]
    evidence_records: list[EvidenceRecord]
    explanation: str


class RankedProfile(TypedDict):
    """A profile with component scores, final rank, and traceable explanation."""

    rank: int
    name: str
    profile_url: str
    current_role: str
    organization: str
    location: str
    headline: str
    about: str
    experience_summary: str
    post_ids: list[str]
    post_urls: list[str]
    engagement_count: int
    semantic_similarity: float
    ecosystem_evidence: float
    engagement_coverage: float
    evidence_quality: float
    final_score: float
    strongest_categories: list[str]
    ecosystem_indicators: list[str]
    evidence_ids: list[str]
    explanation: str


class RunRecord(TypedDict):
    """One isolated execution of the discovery workflow."""

    run_id: str
    phrase: str
    source_type: str
    status: str
    started_at: str
    completed_at: str
    warning: str


class SourceRecord(TypedDict):
    """Provenance for a supplied import, manual URL, or fixture."""

    source_id: str
    run_id: str
    source_type: str
    source_ref: str
    provenance: str
    collected_at: str
    status: str


class CompletenessLedger(TypedDict):
    """Coverage accounting for supplied commenter relationships."""

    run_id: str
    expected_relationships: int
    captured_relationships: int
    excluded_relationships: int
    missing_profile_urls: int
    coverage_pct: float
    notes: str


POST_FIELDS = tuple(
    field for field in PostRecord.__annotations__ if field != "relevance_score"
)
COMMENTER_FIELDS = tuple(CommenterRecord.__annotations__)
REQUIRED_POST_FIELDS = POST_FIELDS
REQUIRED_COMMENTER_FIELDS = tuple(
    field for field in COMMENTER_FIELDS if field != "fixture_id"
)

