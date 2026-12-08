"""Shared end-to-end orchestration for CLI, Streamlit, and tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping, Sequence
from typing import Any

from .analysis import SentenceTransformerEncoder, analyze_profiles
from .capture import capture_commenters
from .config import DEFAULT_PHRASE
from .discovery import discover_posts
from .ingestion import load_commenters, load_posts, validate_posts
from .ranking import rank_profiles
from .schemas import (
    CommenterRecord,
    CompletenessLedger,
    DeduplicatedCommenter,
    PostRecord,
    ProfileAnalysis,
    RankedProfile,
)


@dataclass(frozen=True)
class PipelineResult:
    """All user-facing and traceability data produced by one pipeline run."""

    phrase: str
    selected_posts: list[PostRecord]
    profiles: list[DeduplicatedCommenter]
    relationships: list[CommenterRecord]
    analyses: list[ProfileAnalysis]
    ranked_profiles: list[RankedProfile]
    warning: str | None
    completeness: CompletenessLedger


def run_pipeline(
    phrase: str,
    posts: Sequence[Mapping[str, Any]],
    commenters: Sequence[Mapping[str, Any]],
    *,
    encoder: Any | None = None,
    weights: Mapping[str, float] | None = None,
    threshold: float = 0.35,
    top_k: int = 3,
) -> PipelineResult:
    """Run ingestion, discovery, extraction, analysis, and ranking together."""

    normalized_posts = validate_posts(posts)
    analysis_encoder = encoder if encoder is not None else SentenceTransformerEncoder()
    selected_posts, warning = discover_posts(
        phrase,
        normalized_posts,
        encoder=analysis_encoder,
    )
    capture = capture_commenters(commenters, selected_posts)
    profiles = capture.profiles
    analyses = analyze_profiles(
        profiles,
        encoder=analysis_encoder,
        threshold=threshold,
        top_k=top_k,
    )
    ranked_profiles = rank_profiles(profiles, analyses, weights=weights)
    return PipelineResult(
        phrase=phrase.strip(),
        selected_posts=selected_posts,
        profiles=profiles,
        relationships=capture.relationships,
        analyses=analyses,
        ranked_profiles=ranked_profiles,
        warning=warning,
        completeness=capture.ledger,
    )


def run_pipeline_from_files(
    phrase: str = DEFAULT_PHRASE,
    *,
    posts_path: str | Path,
    commenters_path: str | Path,
    encoder: Any | None = None,
    weights: Mapping[str, float] | None = None,
    threshold: float = 0.35,
    top_k: int = 3,
) -> PipelineResult:
    """Load two authorised local files and run the shared pipeline."""

    return run_pipeline(
        phrase,
        load_posts(posts_path),
        load_commenters(commenters_path),
        encoder=encoder,
        weights=weights,
        threshold=threshold,
        top_k=top_k,
    )
