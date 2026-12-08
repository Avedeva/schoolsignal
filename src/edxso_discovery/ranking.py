"""Explainable weighted ranking for analyzed school-ecosystem profiles."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import isfinite
from typing import Any

from .config import SCORE_WEIGHTS
from .processing import engagement_coverage
from .schemas import RankedProfile


RANKING_COMPONENTS = (
    "semantic_similarity",
    "ecosystem_evidence",
    "engagement_coverage",
)
MAX_MATCHED_CATEGORIES_FOR_FULL_EVIDENCE = 3
MIN_EVIDENCE_FIELDS_FOR_FULL_COVERAGE = 4
_PROFILE_FIELDS = (
    "name",
    "profile_url",
    "current_role",
    "organization",
    "location",
    "headline",
    "about",
    "experience_summary",
    "post_ids",
    "post_urls",
    "engagement_count",
)


def validate_weights(weights: Mapping[str, float] | None = None) -> dict[str, float]:
    """Validate and copy the three ranking weights without silently changing them."""

    supplied = dict(SCORE_WEIGHTS if weights is None else weights)
    missing = [component for component in RANKING_COMPONENTS if component not in supplied]
    if missing:
        raise ValueError(f"Missing ranking weight(s): {', '.join(missing)}")
    extra = [component for component in supplied if component not in RANKING_COMPONENTS]
    if extra:
        raise ValueError(f"Unknown ranking weight(s): {', '.join(extra)}")
    validated = {component: float(supplied[component]) for component in RANKING_COMPONENTS}
    if any(not isfinite(weight) or weight < 0 for weight in validated.values()):
        raise ValueError("Ranking weights must be finite and non-negative")
    if abs(sum(validated.values()) - 1.0) > 1e-9:
        raise ValueError("Ranking weights must sum to 1.0")
    return validated


def _bounded_component(value: Any) -> float:
    try:
        numeric = float(value or 0.0)
    except (TypeError, ValueError):
        numeric = 0.0
    return max(0.0, min(100.0, numeric))


def ecosystem_evidence_score(analysis: Mapping[str, Any]) -> float:
    """Score breadth of inferred indicators and coverage of observed evidence.

    Three matched categories and four supplied professional fields represent
    full coverage. Multiplying the two normalized coverages keeps an inferred
    indicator from scoring highly when the underlying profile evidence is thin.
    """

    matches = analysis.get("matches", [])
    matched_count = sum(
        1 for match in matches if isinstance(match, Mapping) and bool(match.get("matched"))
    )
    if matched_count == 0:
        matched_count = len(analysis.get("ecosystem_indicators", []) or [])
    evidence_count = len(analysis.get("evidence", []) or [])
    if matched_count == 0 or evidence_count == 0:
        return 0.0
    indicator_coverage = min(
        1.0, matched_count / MAX_MATCHED_CATEGORIES_FOR_FULL_EVIDENCE
    )
    evidence_coverage = min(
        1.0, evidence_count / MIN_EVIDENCE_FIELDS_FOR_FULL_COVERAGE
    )
    return round(indicator_coverage * evidence_coverage * 100.0, 2)


def evidence_quality_score(
    profile: Mapping[str, Any], analysis: Mapping[str, Any]
) -> float:
    """Estimate completeness of supplied identity and professional fields."""

    observed_fields = len(analysis.get("evidence", []) or [])
    field_quality = min(80.0, observed_fields / 6.0 * 80.0)
    identity_quality = 20.0 if str(profile.get("profile_url", "") or "").strip() else 0.0
    return round(field_quality + identity_quality, 2)


def calculate_final_score(
    semantic_similarity: float,
    ecosystem_evidence: float,
    engagement_coverage: float,
    *,
    weights: Mapping[str, float] | None = None,
) -> float:
    """Apply validated weights to three 0–100 components."""

    validated = validate_weights(weights)
    components = {
        "semantic_similarity": _bounded_component(semantic_similarity),
        "ecosystem_evidence": _bounded_component(ecosystem_evidence),
        "engagement_coverage": _bounded_component(engagement_coverage),
    }
    return round(
        sum(components[component] * validated[component] for component in RANKING_COMPONENTS),
        2,
    )


def _post_count(profile: Mapping[str, Any]) -> int:
    post_ids = profile.get("post_ids", [])
    if isinstance(post_ids, (list, tuple, set, frozenset)):
        return len(set(post_ids))
    return 0


def _explanation(
    profile: Mapping[str, Any],
    analysis: Mapping[str, Any],
    components: Mapping[str, float],
    weights: Mapping[str, float],
    final_score: float,
) -> str:
    indicators = analysis.get("ecosystem_indicators", []) or []
    evidence = analysis.get("evidence", []) or []
    evidence_ids = [
        str(item.get("evidence_id", ""))
        for item in analysis.get("evidence_records", []) or []
        if isinstance(item, Mapping) and item.get("evidence_id")
    ]
    indicator_text = ", ".join(str(item) for item in indicators) or "none crossed the threshold"
    return (
        f"Final relevance score: {final_score:.2f}/100 = "
        f"({components['semantic_similarity']:.2f} × {weights['semantic_similarity']:.2f}) + "
        f"({components['ecosystem_evidence']:.2f} × {weights['ecosystem_evidence']:.2f}) + "
        f"({components['engagement_coverage']:.2f} × {weights['engagement_coverage']:.2f}). "
        f"Semantic similarity: {components['semantic_similarity']:.2f}/100. "
        f"Ecosystem evidence: {components['ecosystem_evidence']:.2f}/100 from "
        f"{len(evidence)} observed profile field(s). "
        f"Engagement coverage: {components['engagement_coverage']:.2f}/100 from "
        f"{_post_count(profile)} distinct supplied post(s). "
        f"Evidence quality: {components['evidence_quality']:.2f}/100. "
        f"Evidence IDs: {', '.join(evidence_ids) or 'none'}. "
        f"Indicators: {indicator_text}."
    )


def rank_profiles(
    profiles: Sequence[Mapping[str, Any]],
    analyses: Sequence[Mapping[str, Any]],
    *,
    weights: Mapping[str, float] | None = None,
) -> list[RankedProfile]:
    """Combine profile evidence and semantic analyses into a sorted ranking."""

    if len(profiles) != len(analyses):
        raise ValueError("profiles and analyses must have the same length")
    validated_weights = validate_weights(weights)
    ranked: list[tuple[float, int, RankedProfile]] = []
    for index, (profile, analysis) in enumerate(zip(profiles, analyses)):
        components = {
            "semantic_similarity": _bounded_component(
                analysis.get("semantic_similarity", 0.0)
            ),
            "ecosystem_evidence": ecosystem_evidence_score(analysis),
            "engagement_coverage": engagement_coverage(profile),
            "evidence_quality": evidence_quality_score(profile, analysis),
        }
        final_score = calculate_final_score(
            components["semantic_similarity"],
            components["ecosystem_evidence"],
            components["engagement_coverage"],
            weights=validated_weights,
        )
        result: RankedProfile = {
            "rank": 0,
            "name": str(profile.get("name", "") or ""),
            "profile_url": str(profile.get("profile_url", "") or ""),
            "current_role": str(profile.get("current_role", "") or ""),
            "organization": str(profile.get("organization", "") or ""),
            "location": str(profile.get("location", "") or ""),
            "headline": str(profile.get("headline", "") or ""),
            "about": str(profile.get("about", "") or ""),
            "experience_summary": str(profile.get("experience_summary", "") or ""),
            "post_ids": list(profile.get("post_ids", []) or []),
            "post_urls": list(profile.get("post_urls", []) or []),
            "engagement_count": int(profile.get("engagement_count", 0) or 0),
            "semantic_similarity": components["semantic_similarity"],
            "ecosystem_evidence": components["ecosystem_evidence"],
            "engagement_coverage": components["engagement_coverage"],
            "evidence_quality": components["evidence_quality"],
            "final_score": final_score,
            "strongest_categories": list(analysis.get("strongest_categories", []) or []),
            "ecosystem_indicators": list(analysis.get("ecosystem_indicators", []) or []),
            "evidence_ids": [
                str(item.get("evidence_id", ""))
                for item in analysis.get("evidence_records", []) or []
                if isinstance(item, Mapping) and item.get("evidence_id")
            ],
            "explanation": _explanation(
                profile, analysis, components, validated_weights, final_score
            ),
        }
        ranked.append((final_score, index, result))

    ranked.sort(key=lambda item: (-item[0], item[1]))
    results: list[RankedProfile] = []
    for rank, (_, _, result) in enumerate(ranked, start=1):
        result["rank"] = rank
        results.append(result)
    return results
