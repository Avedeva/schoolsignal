"""Deterministic evaluation metrics for fixture and labelled import runs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .pipeline import PipelineResult


class EvaluationError(ValueError):
    """Raised when a regression metric falls below its configured threshold."""


DEFAULT_THRESHOLDS = {
    "post_precision_at_5": 1.0,
    "post_recall_at_5": 1.0,
    "commenter_coverage": 1.0,
    "explanation_evidence_coverage": 1.0,
    "ranking_precision_at_3": 0.66,
}


def load_gold_labels(path: str | Path) -> dict[str, Any]:
    source = Path(path)
    try:
        payload = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvaluationError(f"Unable to load gold labels: {source}") from exc
    if not isinstance(payload, dict):
        raise EvaluationError("Gold labels must be a JSON object")
    return payload


def evaluate_result(
    result: PipelineResult,
    gold: dict[str, Any],
    *,
    k: int = 3,
) -> dict[str, float]:
    """Calculate bounded metrics without treating synthetic labels as real data."""

    relevant_posts = {
        str(post_id)
        for post_id, relevant in dict(gold.get("post_relevance", {})).items()
        if relevant
    }
    selected_ids = {str(post["post_id"]) for post in result.selected_posts}
    true_positives = len(selected_ids & relevant_posts)
    precision = true_positives / len(selected_ids) if selected_ids else 0.0
    recall = true_positives / len(relevant_posts) if relevant_posts else 0.0

    expected = result.completeness["expected_relationships"]
    coverage = (
        result.completeness["captured_relationships"] / expected if expected else 0.0
    )
    relationship_count = result.completeness["captured_relationships"]
    duplicate_rate = (
        max(0, relationship_count - len(result.profiles)) / relationship_count
        if relationship_count
        else 0.0
    )

    profile_labels = {
        str(name): set(labels)
        for name, labels in dict(gold.get("profile_categories", {})).items()
    }
    top_profiles = result.ranked_profiles[: max(1, k)]
    ranking_hits = sum(
        bool(set(row["strongest_categories"]) & profile_labels.get(row["name"], set()))
        for row in top_profiles
    )
    ranking_precision = ranking_hits / len(top_profiles) if top_profiles else 0.0
    evidence_coverage = (
        sum(bool(row.get("evidence_ids")) for row in result.ranked_profiles)
        / len(result.ranked_profiles)
        if result.ranked_profiles
        else 0.0
    )
    return {
        "post_precision_at_5": round(precision, 4),
        "post_recall_at_5": round(recall, 4),
        "commenter_coverage": round(coverage, 4),
        "duplicate_rate": round(duplicate_rate, 4),
        f"ranking_precision_at_{k}": round(ranking_precision, 4),
        "explanation_evidence_coverage": round(evidence_coverage, 4),
    }


def assert_thresholds(
    metrics: dict[str, float],
    *,
    thresholds: dict[str, float] | None = None,
) -> None:
    expected = DEFAULT_THRESHOLDS if thresholds is None else thresholds
    failures = [
        f"{name}={metrics.get(name, 0.0):.4f} < {minimum:.4f}"
        for name, minimum in expected.items()
        if metrics.get(name, 0.0) < minimum
    ]
    if failures:
        raise EvaluationError("Evaluation thresholds failed: " + "; ".join(failures))
