"""Normalize imports, select candidate posts, and deduplicate commenters."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime
from typing import Any
from urllib.parse import unquote, urlsplit, urlunsplit

from .config import ENGAGEMENT_POSTS_FOR_FULL_COVERAGE, POST_LIMIT
from .ingestion import DataValidationError
from .schemas import CommenterRecord, DeduplicatedCommenter, PostRecord


_TOKEN_PATTERN = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_PROFILE_PATH_PREFIXES = ("/in/", "/pub/")
_POST_PATH_PREFIXES = ("/posts/", "/feed/update/", "/pulse/")


def normalize_text(value: Any) -> str:
    """Return a trimmed, single-spaced string; missing values become empty."""

    if value is None:
        return ""
    try:
        if value != value:  # NaN-like values, without importing pandas.
            return ""
    except Exception:
        pass
    return " ".join(str(value).split())


def _normalize_linkedin_url(
    value: Any,
    prefixes: tuple[str, ...],
    demo_prefixes: tuple[str, ...] = (),
) -> str:
    raw = normalize_text(value)
    if not raw:
        return ""
    candidate = raw if "://" in raw else f"https://{raw}"
    try:
        parsed = urlsplit(candidate)
        host = (parsed.hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    path = unquote(parsed.path or "").strip()
    if not path.startswith("/"):
        path = f"/{path}"
    path = re.sub(r"/{2,}", "/", path).rstrip("/")
    lower_path = path.lower()
    if host == "example.com" and any(
        lower_path.startswith(prefix) for prefix in demo_prefixes
    ):
        return urlunsplit(("https", "example.com", lower_path, "", ""))
    if host != "linkedin.com" and not host.endswith(".linkedin.com"):
        return ""
    if not any(lower_path.startswith(prefix) for prefix in prefixes):
        return ""
    return urlunsplit(("https", "www.linkedin.com", path.lower(), "", ""))


def normalize_profile_url(value: Any) -> str:
    """Normalize a LinkedIn or clearly synthetic example.com profile URL."""

    return _normalize_linkedin_url(value, _PROFILE_PATH_PREFIXES, ("/profiles/",))


def normalize_post_url(value: Any) -> str:
    """Normalize a LinkedIn or clearly synthetic example.com post URL."""

    return _normalize_linkedin_url(value, _POST_PATH_PREFIXES, ("/posts/",))


def normalize_published_at(value: Any) -> str:
    """Return an ISO date/time string, raising for a non-empty invalid date."""

    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    raw = normalize_text(value)
    if not raw:
        raise DataValidationError("published_at cannot be blank during normalization")
    candidate = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    try:
        parsed = datetime.fromisoformat(candidate)
    except ValueError:
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError as exc:
            raise DataValidationError(f"Invalid published_at value: {raw!r}") from exc
    return parsed.isoformat()


def normalize_posts(posts: Sequence[Mapping[str, Any]]) -> list[PostRecord]:
    """Normalize post text, URLs, and dates while retaining all schema fields."""

    normalized: list[PostRecord] = []
    for post in posts:
        normalized.append(
            {
                "post_id": normalize_text(post.get("post_id")),
                "post_url": normalize_post_url(post.get("post_url")),
                "author_name": normalize_text(post.get("author_name")),
                "published_at": normalize_published_at(post.get("published_at")),
                "snippet": normalize_text(post.get("snippet")),
                "source_type": normalize_text(post.get("source_type")),
            }
        )
    return normalized


def normalize_commenters(
    commenters: Sequence[Mapping[str, Any]],
) -> list[CommenterRecord]:
    """Normalize commenter fields and blank invalid profile URLs.

    Invalid profile URLs are not fatal to the whole import. They become empty,
    which prevents unsafe URL-based merging while retaining the other supplied
    evidence for review.
    """

    fields = (
        "post_id",
        "name",
        "profile_url",
        "current_role",
        "organization",
        "location",
        "headline",
        "about",
        "experience_summary",
    )
    normalized: list[CommenterRecord] = []
    for commenter in commenters:
        row: CommenterRecord = {
            field: normalize_text(commenter.get(field)) for field in fields  # type: ignore[typeddict-item]
        }
        row["profile_url"] = normalize_profile_url(commenter.get("profile_url"))
        if "fixture_id" in commenter:
            row["fixture_id"] = normalize_text(commenter.get("fixture_id"))
        normalized.append(row)
    return normalized


def tokenize(text: Any) -> set[str]:
    """Tokenize text for the deterministic Phase 2 candidate scorer."""

    return {token.lower() for token in _TOKEN_PATTERN.findall(normalize_text(text))}


def token_overlap_score(phrase: str, snippet: str) -> float:
    """Return a 0–1 phrase/snippet overlap score.

    This is a transparent candidate gate for Phase 2. The injected scorer hook
    lets Phase 3 add embedding similarity without changing post selection.
    """

    phrase_tokens = tokenize(phrase)
    snippet_tokens = tokenize(snippet)
    if not phrase_tokens or not snippet_tokens:
        return 0.0
    overlap = phrase_tokens & snippet_tokens
    coverage = len(overlap) / len(phrase_tokens)
    jaccard = len(overlap) / len(phrase_tokens | snippet_tokens)
    return (0.75 * coverage) + (0.25 * jaccard)


def _date_sort_key(value: str) -> datetime:
    parsed = normalize_published_at(value)
    candidate = parsed[:-1] + "+00:00" if parsed.endswith("Z") else parsed
    try:
        return datetime.fromisoformat(candidate).replace(tzinfo=None)
    except ValueError:
        return datetime.min


def select_posts_by_scores(
    posts: Sequence[Mapping[str, Any]],
    scores: Sequence[float],
    *,
    limit: int = POST_LIMIT,
) -> list[PostRecord]:
    """Select scored posts, newest first, retaining the displayed score."""

    if len(posts) != len(scores):
        raise ValueError("posts and scores must have the same length")
    if limit < 1:
        raise ValueError("limit must be at least 1")
    normalized_posts = normalize_posts(posts)
    scored: list[tuple[float, PostRecord]] = []
    for post, score in zip(normalized_posts, scores):
        numeric_score = float(score)
        if numeric_score > 0:
            post["relevance_score"] = round(numeric_score * 100.0, 2)
            scored.append((numeric_score, post))
    scored.sort(
        key=lambda item: (_date_sort_key(item[1]["published_at"]), item[0]),
        reverse=True,
    )
    return [post for _, post in scored[:limit]]


def select_relevant_posts(
    posts: Sequence[Mapping[str, Any]],
    phrase: str,
    *,
    limit: int = POST_LIMIT,
    relevance_scorer: Callable[[str, str], float] = token_overlap_score,
) -> list[PostRecord]:
    """Select up to ``limit`` qualifying posts, newest first.

    A post qualifies when the scorer returns a value greater than zero. The
    default scorer is deliberately lightweight and explainable; Phase 3 can
    pass an embedding-based scorer. Dates are normalized before sorting.
    """

    phrase = normalize_text(phrase)
    if not phrase:
        raise ValueError("phrase cannot be blank")
    if limit < 1:
        raise ValueError("limit must be at least 1")

    scores = [relevance_scorer(phrase, post.get("snippet", "")) for post in posts]
    return select_posts_by_scores(posts, scores, limit=limit)


def selection_warning(selected_count: int, *, limit: int = POST_LIMIT) -> str | None:
    """Return the user-facing warning required when fewer than ``limit`` posts exist."""

    if selected_count >= limit:
        return None
    return f"Only {selected_count} qualifying post(s) were supplied; requested up to {limit}."


def _first_nonempty(current: str, incoming: Any) -> str:
    return current or normalize_text(incoming)


def _new_profile_record(commenter: Mapping[str, Any]) -> DeduplicatedCommenter:
    return {
        "name": normalize_text(commenter.get("name")),
        "profile_url": normalize_profile_url(commenter.get("profile_url")),
        "current_role": normalize_text(commenter.get("current_role")),
        "organization": normalize_text(commenter.get("organization")),
        "location": normalize_text(commenter.get("location")),
        "headline": normalize_text(commenter.get("headline")),
        "about": normalize_text(commenter.get("about")),
        "experience_summary": normalize_text(commenter.get("experience_summary")),
        "post_ids": [],
        "post_urls": [],
        "engagement_count": 0,
    }


def _add_relationship(
    profile: DeduplicatedCommenter,
    commenter: Mapping[str, Any],
    post_urls: Mapping[str, str],
) -> None:
    post_id = normalize_text(commenter.get("post_id"))
    if post_id and post_id not in profile["post_ids"]:
        profile["post_ids"].append(post_id)
        post_url = normalize_text(post_urls.get(post_id, ""))
        if post_url and post_url not in profile["post_urls"]:
            profile["post_urls"].append(post_url)
        profile["engagement_count"] = len(profile["post_ids"])


def deduplicate_commenters(
    commenters: Sequence[Mapping[str, Any]],
    posts: Sequence[Mapping[str, Any]] | None = None,
) -> list[DeduplicatedCommenter]:
    """Merge profiles by normalized URL and retain every post relationship.

    Rows without a valid profile URL are never merged by name. Exact duplicate
    anonymous relationships are removed, but the same displayed name on two
    posts remains two records because identity cannot be safely established.
    """

    normalized_commenters = normalize_commenters(commenters)
    post_urls = {
        normalize_text(post.get("post_id")): normalize_text(post.get("post_url"))
        for post in (posts or [])
    }
    by_profile: dict[str, DeduplicatedCommenter] = {}
    output: list[DeduplicatedCommenter] = []
    seen_anonymous_relationships: set[tuple[str, ...]] = set()
    evidence_fields = (
        "post_id",
        "name",
        "current_role",
        "organization",
        "location",
        "headline",
        "about",
        "experience_summary",
    )

    for commenter in normalized_commenters:
        profile_url = normalize_profile_url(commenter.get("profile_url"))
        if profile_url:
            if profile_url not in by_profile:
                by_profile[profile_url] = _new_profile_record(commenter)
                output.append(by_profile[profile_url])
            profile = by_profile[profile_url]
            for field in (
                "name",
                "current_role",
                "organization",
                "location",
                "headline",
                "about",
                "experience_summary",
            ):
                profile[field] = _first_nonempty(profile[field], commenter.get(field))  # type: ignore[literal-required]
            _add_relationship(profile, commenter, post_urls)
            continue

        relationship_key = tuple(normalize_text(commenter.get(field)) for field in evidence_fields)
        if relationship_key in seen_anonymous_relationships:
            continue
        seen_anonymous_relationships.add(relationship_key)
        profile = _new_profile_record(commenter)
        _add_relationship(profile, commenter, post_urls)
        output.append(profile)

    return output


def engagement_coverage(
    commenter: Mapping[str, Any],
    full_coverage_posts: int = ENGAGEMENT_POSTS_FOR_FULL_COVERAGE,
) -> float:
    """Return the Phase 2 engagement coverage component on a 0–100 scale."""

    if full_coverage_posts < 1:
        raise ValueError("full_coverage_posts must be at least 1")
    post_ids = commenter.get("post_ids", [])
    count = (
        len(set(post_ids))
        if isinstance(post_ids, (list, tuple, set, frozenset))
        else 0
    )
    return min(100.0, count / full_coverage_posts * 100.0)
