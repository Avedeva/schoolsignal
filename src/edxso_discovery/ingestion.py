"""Load and validate the import-first data sources.

The module deliberately does not contact LinkedIn. It accepts local CSV/JSON
records supplied by an authorised user or a clearly labeled fixture source.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from .schemas import (
    COMMENTER_FIELDS,
    POST_FIELDS,
    REQUIRED_COMMENTER_FIELDS,
    REQUIRED_POST_FIELDS,
    CommenterRecord,
    PostRecord,
)


class DataValidationError(ValueError):
    """Raised when an imported file cannot satisfy the expected row schema."""


PathLike = str | Path


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _as_record_list(payload: Any, path: Path) -> list[dict[str, Any]]:
    """Convert supported JSON shapes into a list of mapping records."""

    if isinstance(payload, Mapping):
        for key in ("records", "posts", "commenters"):
            if key in payload:
                payload = payload[key]
                break
        else:
            raise DataValidationError(
                f"{path.name}: JSON must contain a list or a records/posts/commenters list"
            )

    if not isinstance(payload, list):
        raise DataValidationError(f"{path.name}: expected a list of records")
    if not payload:
        raise DataValidationError(f"{path.name}: no records were supplied")

    records: list[dict[str, Any]] = []
    for index, record in enumerate(payload, start=1):
        if not isinstance(record, Mapping):
            raise DataValidationError(
                f"{path.name}: record {index} must be an object"
            )
        records.append(dict(record))
    return records


def load_records(path: PathLike) -> list[dict[str, Any]]:
    """Read a UTF-8 CSV or JSON file into dictionaries.

    JSON may be a list of objects or an object containing ``records``,
    ``posts``, or ``commenters``. Values are intentionally not normalized here;
    normalization is a separate, testable Phase 2 operation.
    """

    source = Path(path)
    if not source.exists():
        raise FileNotFoundError(f"Input file does not exist: {source}")
    if not source.is_file():
        raise DataValidationError(f"Input path is not a file: {source}")

    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames is None:
                raise DataValidationError(f"{source.name}: CSV has no header row")
            if any(field is None or not field.strip() for field in reader.fieldnames):
                raise DataValidationError(f"{source.name}: CSV contains an empty header")
            records = [dict(row) for row in reader]
        if not records:
            raise DataValidationError(f"{source.name}: no records were supplied")
        return records

    if suffix == ".json":
        try:
            with source.open("r", encoding="utf-8-sig") as handle:
                payload = json.load(handle)
        except json.JSONDecodeError as exc:
            raise DataValidationError(f"{source.name}: invalid JSON: {exc.msg}") from exc
        return _as_record_list(payload, source)

    raise DataValidationError(
        f"Unsupported input format {suffix or '<none>'}; use a .csv or .json file"
    )


def _validate_records(
    records: Sequence[Mapping[str, Any]],
    required_fields: Sequence[str],
    record_type: str,
) -> None:
    if not records:
        raise DataValidationError(f"{record_type}: no records were supplied")

    errors: list[str] = []
    for index, record in enumerate(records, start=1):
        if not isinstance(record, Mapping):
            errors.append(f"record {index} must be an object")
            continue
        missing = [field for field in required_fields if field not in record]
        if missing:
            errors.append(f"record {index} is missing fields: {', '.join(missing)}")
    if errors:
        raise DataValidationError(f"{record_type} validation failed: {'; '.join(errors)}")


def validate_posts(records: Sequence[Mapping[str, Any]]) -> list[PostRecord]:
    """Validate post fields and identifiers without changing their values."""

    _validate_records(records, REQUIRED_POST_FIELDS, "posts")
    seen_ids: set[str] = set()
    validated: list[PostRecord] = []
    errors: list[str] = []
    for index, record in enumerate(records, start=1):
        post_id = str(record.get("post_id", "")).strip()
        if not post_id:
            errors.append(f"record {index} has a blank post_id")
        elif post_id in seen_ids:
            errors.append(f"record {index} duplicates post_id {post_id!r}")
        seen_ids.add(post_id)
        if _is_blank(record.get("published_at")):
            errors.append(f"record {index} has a blank published_at")
        if _is_blank(record.get("source_type")):
            errors.append(f"record {index} has a blank source_type")
        validated.append({field: record.get(field, "") for field in POST_FIELDS})  # type: ignore[typeddict-item]
    if errors:
        raise DataValidationError(f"posts validation failed: {'; '.join(errors)}")
    return validated


def validate_commenters(
    records: Sequence[Mapping[str, Any]],
) -> list[CommenterRecord]:
    """Validate commenter relationship fields while allowing duplicate rows.

    Duplicate commenter/post rows are handled by the processing layer because
    deduplication needs normalized profile URLs and must preserve traceability.
    """

    _validate_records(records, REQUIRED_COMMENTER_FIELDS, "commenters")
    validated: list[CommenterRecord] = []
    errors: list[str] = []
    for index, record in enumerate(records, start=1):
        if _is_blank(record.get("post_id")):
            errors.append(f"record {index} has a blank post_id")
        if _is_blank(record.get("name")):
            errors.append(f"record {index} has a blank name")
        validated.append(  # type: ignore[typeddict-item]
            {field: record.get(field, "") for field in REQUIRED_COMMENTER_FIELDS}
        )
        if "fixture_id" in record:
            validated[-1]["fixture_id"] = record["fixture_id"]  # type: ignore[literal-required]
    if errors:
        raise DataValidationError(f"commenters validation failed: {'; '.join(errors)}")
    return validated


def load_posts(path: PathLike) -> list[PostRecord]:
    """Load and validate posts from CSV or JSON."""

    return validate_posts(load_records(path))


def load_commenters(path: PathLike) -> list[CommenterRecord]:
    """Load and validate commenter/post relationships from CSV or JSON."""

    return validate_commenters(load_records(path))
