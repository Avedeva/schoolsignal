"""CSV and JSON serialization for traceable pipeline results."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any

from .pipeline import PipelineResult


_CSV_FIELDS = (
    "rank",
    "name",
    "profile_url",
    "current_role",
    "organization",
    "location",
    "semantic_similarity",
    "ecosystem_evidence",
    "engagement_coverage",
    "evidence_quality",
    "final_score",
    "strongest_categories",
    "ecosystem_indicators",
    "evidence_ids",
    "post_ids",
    "post_urls",
    "explanation",
)


def _csv_row(profile: dict[str, Any]) -> dict[str, Any]:
    row = {field: profile.get(field, "") for field in _CSV_FIELDS}
    for field in (
        "strongest_categories",
        "ecosystem_indicators",
        "evidence_ids",
        "post_ids",
        "post_urls",
    ):
        row[field] = json.dumps(profile.get(field, []) or [], ensure_ascii=False)
    return row


def export_csv(result: PipelineResult) -> str:
    """Return ranked profiles as UTF-8 CSV text with relationship traceability."""

    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=_CSV_FIELDS)
    writer.writeheader()
    for profile in result.ranked_profiles:
        writer.writerow(_csv_row(profile))
    return output.getvalue()


def export_json(result: PipelineResult) -> str:
    """Return full results, analyses, and post relationships as JSON text."""

    payload = {
        "phrase": result.phrase,
        "warning": result.warning,
        "posts": result.selected_posts,
        "relationships": result.relationships,
        "profiles": result.ranked_profiles,
        "analyses": result.analyses,
        "completeness": result.completeness,
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def export_posts_csv(result: PipelineResult) -> str:
    """Return selected post records as a flat CSV for downstream review."""

    fields = (
        "post_id",
        "post_url",
        "author_name",
        "author_profile_url",
        "published_at",
        "snippet",
        "source_type",
        "relevance_score",
    )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for post in result.selected_posts:
        writer.writerow({field: post.get(field, "") for field in fields})
    return output.getvalue()


def export_relationships_csv(result: PipelineResult) -> str:
    """Return one row per ranked profile/post relationship."""

    fields = ("rank", "name", "profile_url", "post_id", "post_url")
    post_urls = {
        str(post.get("post_id", "")): str(post.get("post_url", "") or "")
        for post in result.selected_posts
    }
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for profile in result.ranked_profiles:
        for post_id in profile.get("post_ids", []) or []:
            writer.writerow(
                {
                    "rank": profile.get("rank", ""),
                    "name": profile.get("name", ""),
                    "profile_url": profile.get("profile_url", ""),
                    "post_id": post_id,
                    "post_url": post_urls.get(str(post_id), ""),
                }
            )
    return output.getvalue()


def export_evidence_csv(result: PipelineResult) -> str:
    """Return observed evidence records without flattening inferred labels."""

    fields = (
        "evidence_id",
        "name",
        "profile_url",
        "field_name",
        "value",
        "provenance",
        "verified",
        "source_ref",
    )
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    for analysis in result.analyses:
        for record in analysis.get("evidence_records", []) or []:
            writer.writerow(
                {
                    "evidence_id": record.get("evidence_id", ""),
                    "name": analysis.get("name", ""),
                    "profile_url": analysis.get("profile_url", ""),
                    "field_name": record.get("field_name", ""),
                    "value": record.get("value", ""),
                    "provenance": record.get("provenance", ""),
                    "verified": record.get("verified", False),
                    "source_ref": record.get("source_ref", ""),
                }
            )
    return output.getvalue()


def export_completeness_csv(result: PipelineResult) -> str:
    """Return the source-coverage ledger as one CSV row."""

    fields = tuple(result.completeness)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=fields)
    writer.writeheader()
    writer.writerow(result.completeness)
    return output.getvalue()


def write_exports(
    result: PipelineResult,
    output_dir: str | Path,
    *,
    stem: str = "school_influencer_results",
    export_format: str = "both",
) -> dict[str, Path]:
    """Write requested exports and return the created paths."""

    if export_format not in {"csv", "json", "both"}:
        raise ValueError("export_format must be csv, json, or both")
    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}
    if export_format in {"csv", "both"}:
        csv_path = destination / f"{stem}.csv"
        csv_path.write_text(export_csv(result), encoding="utf-8", newline="")
        paths["csv"] = csv_path
        posts_path = destination / f"{stem}_posts.csv"
        posts_path.write_text(export_posts_csv(result), encoding="utf-8", newline="")
        paths["posts_csv"] = posts_path
        relationships_path = destination / f"{stem}_relationships.csv"
        relationships_path.write_text(
            export_relationships_csv(result), encoding="utf-8", newline=""
        )
        paths["relationships_csv"] = relationships_path
        evidence_path = destination / f"{stem}_evidence.csv"
        evidence_path.write_text(export_evidence_csv(result), encoding="utf-8", newline="")
        paths["evidence_csv"] = evidence_path
        completeness_path = destination / f"{stem}_completeness.csv"
        completeness_path.write_text(
            export_completeness_csv(result), encoding="utf-8", newline=""
        )
        paths["completeness_csv"] = completeness_path
    if export_format in {"json", "both"}:
        json_path = destination / f"{stem}.json"
        json_path.write_text(export_json(result), encoding="utf-8")
        paths["json"] = json_path
    return paths
