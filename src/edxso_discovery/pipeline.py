"""Shared end-to-end orchestration for CLI, Streamlit, and tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from collections.abc import Mapping, Sequence
from typing import Any

from .analysis import SentenceTransformerEncoder, analyze_profiles, semantic_text_scores
from .config import DEFAULT_PHRASE
from .ingestion import load_commenters, load_posts, validate_commenters, validate_posts
from .processing import (
    deduplicate_commenters,
    normalize_commenters,
    normalize_posts,
    select_posts_by_scores,
    selection_warning,
)
from .ranking import rank_profiles
from .schemas import DeduplicatedCommenter, PostRecord, ProfileAnalysis, RankedProfile


@dataclass(frozen=True)
class PipelineResult:
    """All user-facing and traceability data produced by one pipeline run."""

    phrase: str
    selected_posts: list[PostRecord]
    profiles: list[DeduplicatedCommenter]
    analyses: list[ProfileAnalysis]
    ranked_profiles: list[RankedProfile]
    warning: str | None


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

    normalized_posts = normalize_posts(validate_posts(posts))
    normalized_commenters = normalize_commenters(validate_commenters(commenters))
    analysis_encoder = encoder if encoder is not None else SentenceTransformerEncoder()
    post_scores = semantic_text_scores(
        phrase,
        [post["snippet"] for post in normalized_posts],
        analysis_encoder,
    )
    selected_posts = select_posts_by_scores(normalized_posts, post_scores)
    selected_post_ids = {post["post_id"] for post in selected_posts}
    selected_commenters = [
        commenter
        for commenter in normalized_commenters
        if commenter["post_id"] in selected_post_ids
    ]
    profiles = deduplicate_commenters(selected_commenters, selected_posts)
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
        analyses=analyses,
        ranked_profiles=ranked_profiles,
        warning=selection_warning(len(selected_posts)),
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
