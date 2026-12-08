"""Run-scoped SQLite persistence for auditable local discovery runs."""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schemas import (
    CommenterRecord,
    CompletenessLedger,
    DeduplicatedCommenter,
    EvidenceRecord,
    PostRecord,
    RunRecord,
    SourceRecord,
)


SCHEMA_VERSION = 1


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteStore:
    """Small SQLite repository with foreign-key and run-isolation guarantees."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self.path = str(path)
        self.connection = sqlite3.connect(self.path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self._create_schema()

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "SQLiteStore":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def _create_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS schema_meta (
                version INTEGER PRIMARY KEY,
                applied_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                phrase TEXT NOT NULL,
                source_type TEXT NOT NULL,
                status TEXT NOT NULL,
                started_at TEXT NOT NULL,
                completed_at TEXT NOT NULL DEFAULT '',
                warning TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS sources (
                source_id TEXT NOT NULL,
                run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                source_type TEXT NOT NULL,
                source_ref TEXT NOT NULL,
                provenance TEXT NOT NULL,
                collected_at TEXT NOT NULL,
                status TEXT NOT NULL,
                PRIMARY KEY (run_id, source_id)
            );
            CREATE TABLE IF NOT EXISTS posts (
                run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                post_id TEXT NOT NULL,
                post_url TEXT NOT NULL,
                author_name TEXT NOT NULL,
                published_at TEXT NOT NULL,
                snippet TEXT NOT NULL,
                source_type TEXT NOT NULL,
                relevance_score REAL,
                discovery_method TEXT NOT NULL DEFAULT 'import',
                source_ref TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (run_id, post_id)
            );
            CREATE TABLE IF NOT EXISTS commenters (
                run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                relationship_id TEXT NOT NULL,
                post_id TEXT NOT NULL,
                name TEXT NOT NULL,
                profile_url TEXT NOT NULL,
                current_role TEXT NOT NULL,
                organization TEXT NOT NULL,
                location TEXT NOT NULL,
                headline TEXT NOT NULL,
                about TEXT NOT NULL,
                experience_summary TEXT NOT NULL,
                source_ref TEXT NOT NULL DEFAULT '',
                PRIMARY KEY (run_id, relationship_id)
            );
            CREATE TABLE IF NOT EXISTS profiles (
                run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                profile_key TEXT NOT NULL,
                name TEXT NOT NULL,
                profile_url TEXT NOT NULL,
                current_role TEXT NOT NULL,
                organization TEXT NOT NULL,
                location TEXT NOT NULL,
                headline TEXT NOT NULL,
                about TEXT NOT NULL,
                experience_summary TEXT NOT NULL,
                post_ids_json TEXT NOT NULL,
                post_urls_json TEXT NOT NULL,
                engagement_count INTEGER NOT NULL,
                PRIMARY KEY (run_id, profile_key)
            );
            CREATE TABLE IF NOT EXISTS evidence (
                run_id TEXT NOT NULL REFERENCES runs(run_id) ON DELETE CASCADE,
                evidence_id TEXT NOT NULL,
                profile_key TEXT NOT NULL,
                field_name TEXT NOT NULL,
                value TEXT NOT NULL,
                provenance TEXT NOT NULL,
                verified INTEGER NOT NULL,
                source_ref TEXT NOT NULL,
                PRIMARY KEY (run_id, evidence_id),
                FOREIGN KEY (run_id, profile_key) REFERENCES profiles(run_id, profile_key) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS completeness (
                run_id TEXT PRIMARY KEY REFERENCES runs(run_id) ON DELETE CASCADE,
                expected_relationships INTEGER NOT NULL,
                captured_relationships INTEGER NOT NULL,
                excluded_relationships INTEGER NOT NULL,
                missing_profile_urls INTEGER NOT NULL,
                coverage_pct REAL NOT NULL,
                notes TEXT NOT NULL
            );
            INSERT OR IGNORE INTO schema_meta(version, applied_at) VALUES (1, '"""
            + utc_now()
            + "');")
        self.connection.commit()

    def create_run(
        self,
        phrase: str,
        source_type: str,
        *,
        run_id: str | None = None,
        status: str = "started",
    ) -> RunRecord:
        run_id = run_id or uuid.uuid4().hex
        started_at = utc_now()
        self.connection.execute(
            "INSERT INTO runs(run_id, phrase, source_type, status, started_at) VALUES (?, ?, ?, ?, ?)",
            (run_id, phrase.strip(), source_type.strip(), status, started_at),
        )
        self.connection.commit()
        return {
            "run_id": run_id,
            "phrase": phrase.strip(),
            "source_type": source_type.strip(),
            "status": status,
            "started_at": started_at,
            "completed_at": "",
            "warning": "",
        }

    def finish_run(
        self,
        run_id: str,
        *,
        status: str = "completed",
        warning: str = "",
    ) -> None:
        self.connection.execute(
            "UPDATE runs SET status = ?, completed_at = ?, warning = ? WHERE run_id = ?",
            (status, utc_now(), warning, run_id),
        )
        self.connection.commit()

    def save_source(self, source: SourceRecord) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO sources(source_id, run_id, source_type, source_ref, provenance, collected_at, status) VALUES (?, ?, ?, ?, ?, ?, ?)",
            tuple(source[field] for field in ("source_id", "run_id", "source_type", "source_ref", "provenance", "collected_at", "status")),
        )
        self.connection.commit()

    def save_posts(self, run_id: str, posts: Iterable[PostRecord], *, source_ref: str = "") -> None:
        self.connection.executemany(
            "INSERT OR REPLACE INTO posts(run_id, post_id, post_url, author_name, published_at, snippet, source_type, relevance_score, source_ref) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    run_id,
                    post["post_id"],
                    post["post_url"],
                    post["author_name"],
                    post["published_at"],
                    post["snippet"],
                    post["source_type"],
                    post.get("relevance_score"),
                    source_ref,
                )
                for post in posts
            ],
        )
        self.connection.commit()

    def save_commenters(
        self,
        run_id: str,
        commenters: Iterable[CommenterRecord],
        *,
        source_ref: str = "",
    ) -> None:
        rows = []
        for index, commenter in enumerate(commenters, start=1):
            relationship_id = (
                f"{commenter['post_id']}:{index}:{commenter.get('fixture_id', '')}"
            )
            rows.append(
                (
                    run_id,
                    relationship_id,
                    commenter["post_id"],
                    commenter["name"],
                    commenter["profile_url"],
                    commenter["current_role"],
                    commenter["organization"],
                    commenter["location"],
                    commenter["headline"],
                    commenter["about"],
                    commenter["experience_summary"],
                    source_ref,
                )
            )
        self.connection.executemany(
            "INSERT OR REPLACE INTO commenters(run_id, relationship_id, post_id, name, profile_url, current_role, organization, location, headline, about, experience_summary, source_ref) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.connection.commit()

    def save_profiles(self, run_id: str, profiles: Iterable[DeduplicatedCommenter]) -> None:
        rows = []
        for index, profile in enumerate(profiles, start=1):
            profile_key = profile["profile_url"] or f"anonymous:{index}:{profile['name']}"
            rows.append(
                (
                    run_id,
                    profile_key,
                    profile["name"],
                    profile["profile_url"],
                    profile["current_role"],
                    profile["organization"],
                    profile["location"],
                    profile["headline"],
                    profile["about"],
                    profile["experience_summary"],
                    json.dumps(profile["post_ids"]),
                    json.dumps(profile["post_urls"]),
                    profile["engagement_count"],
                )
            )
        self.connection.executemany(
            "INSERT OR REPLACE INTO profiles(run_id, profile_key, name, profile_url, current_role, organization, location, headline, about, experience_summary, post_ids_json, post_urls_json, engagement_count) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        self.connection.commit()

    def save_evidence(self, evidence: Iterable[EvidenceRecord]) -> None:
        self.connection.executemany(
            "INSERT OR REPLACE INTO evidence(run_id, evidence_id, profile_key, field_name, value, provenance, verified, source_ref) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    item["run_id"],
                    item["evidence_id"],
                    item["profile_key"],
                    item["field_name"],
                    item["value"],
                    item["provenance"],
                    int(item["verified"]),
                    item["source_ref"],
                )
                for item in evidence
            ],
        )
        self.connection.commit()

    def save_completeness(self, ledger: CompletenessLedger) -> None:
        self.connection.execute(
            "INSERT OR REPLACE INTO completeness(run_id, expected_relationships, captured_relationships, excluded_relationships, missing_profile_urls, coverage_pct, notes) VALUES (?, ?, ?, ?, ?, ?, ?)",
            tuple(ledger[field] for field in ("run_id", "expected_relationships", "captured_relationships", "excluded_relationships", "missing_profile_urls", "coverage_pct", "notes")),
        )
        self.connection.commit()

    def snapshot(self, run_id: str) -> dict[str, Any]:
        run = self.connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        if run is None:
            raise KeyError(f"Unknown run_id: {run_id}")
        return {
            "run": dict(run),
            "source_count": self._count("sources", run_id),
            "post_count": self._count("posts", run_id),
            "commenter_relationship_count": self._count("commenters", run_id),
            "profile_count": self._count("profiles", run_id),
            "evidence_count": self._count("evidence", run_id),
            "completeness": self.connection.execute("SELECT * FROM completeness WHERE run_id = ?", (run_id,)).fetchone(),
        }

    def _count(self, table: str, run_id: str) -> int:
        row = self.connection.execute(f"SELECT COUNT(*) AS count FROM {table} WHERE run_id = ?", (run_id,)).fetchone()
        return int(row["count"])

    def delete_run(self, run_id: str) -> None:
        self.connection.execute("DELETE FROM runs WHERE run_id = ?", (run_id,))
        self.connection.commit()

    def list_runs(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM runs ORDER BY started_at DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def persist_pipeline_result(
    result: Any,
    store: SQLiteStore,
    *,
    source_type: str,
    source_ref: str = "",
) -> str:
    """Persist one PipelineResult and return its local run ID."""

    run = store.create_run(result.phrase, source_type)
    run_id = run["run_id"]
    store.save_source(
        {
            "source_id": "primary",
            "run_id": run_id,
            "source_type": source_type,
            "source_ref": source_ref,
            "provenance": source_type,
            "collected_at": run["started_at"],
            "status": "supplied",
        }
    )
    store.save_posts(run_id, result.selected_posts, source_ref=source_ref)
    store.save_commenters(run_id, result.relationships, source_ref=source_ref)
    store.save_profiles(run_id, result.profiles)
    evidence = []
    for analysis in result.analyses:
        for record in analysis.get("evidence_records", []):
            evidence.append({**record, "run_id": run_id})
    store.save_evidence(evidence)
    ledger = {**result.completeness, "run_id": run_id}
    store.save_completeness(ledger)
    store.finish_run(run_id, warning=result.warning or "")
    return run_id

