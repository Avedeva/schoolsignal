import pytest

from edxso_discovery.analysis import OfflineDemoEncoder
from edxso_discovery.pipeline import run_pipeline_from_files
from edxso_discovery.storage import SQLiteStore, persist_pipeline_result


ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def test_sqlite_store_round_trips_run_and_run_scoped_records() -> None:
    with SQLiteStore() as store:
        run = store.create_run("K12 B2B Sales", "synthetic_fixture", run_id="run-a")
        store.save_source(
            {
                "source_id": "fixture",
                "run_id": run["run_id"],
                "source_type": "synthetic_fixture",
                "source_ref": "data/fixtures",
                "provenance": "synthetic test dataset",
                "collected_at": run["started_at"],
                "status": "supplied",
            }
        )
        store.save_posts(
            run["run_id"],
            [
                {
                    "post_id": "p1",
                    "post_url": "https://example.com/posts/p1",
                    "author_name": "DEMO AUTHOR",
                    "published_at": "2026-12-01",
                    "snippet": "DEMO DATA: K12 B2B Sales",
                    "source_type": "synthetic_fixture",
                }
            ],
        )
        store.save_completeness(
            {
                "run_id": run["run_id"],
                "expected_relationships": 1,
                "captured_relationships": 1,
                "excluded_relationships": 0,
                "missing_profile_urls": 0,
                "coverage_pct": 100.0,
                "notes": "fixture is complete",
            }
        )
        store.finish_run(run["run_id"])
        snapshot = store.snapshot(run["run_id"])
        assert snapshot["run"]["status"] == "completed"
        assert snapshot["source_count"] == 1
        assert snapshot["post_count"] == 1
        assert snapshot["completeness"]["coverage_pct"] == 100.0


def test_sqlite_delete_run_cascades_without_touching_other_runs() -> None:
    with SQLiteStore() as store:
        store.create_run("one", "fixture", run_id="run-a")
        store.create_run("two", "fixture", run_id="run-b")
        store.delete_run("run-a")
        with pytest.raises(KeyError):
            store.snapshot("run-a")
        assert store.snapshot("run-b")["run"]["phrase"] == "two"


def test_sqlite_rejects_evidence_for_unknown_profile() -> None:
    with SQLiteStore() as store:
        store.create_run("phrase", "fixture", run_id="run-a")
        with pytest.raises(Exception):
            store.save_evidence(
                [
                    {
                        "run_id": "run-a",
                        "evidence_id": "e1",
                        "profile_key": "missing",
                        "field_name": "role",
                        "value": "Education advisor",
                        "provenance": "supplied",
                        "verified": True,
                        "source_ref": "fixture",
                    }
                ]
            )


def test_pipeline_result_persists_relationships_evidence_and_ledger() -> None:
    result = run_pipeline_from_files(
        "K12 B2B Sales",
        posts_path=ROOT / "data" / "fixtures" / "demo_posts.csv",
        commenters_path=ROOT / "data" / "fixtures" / "demo_commenters.csv",
        encoder=OfflineDemoEncoder(),
    )
    with SQLiteStore() as store:
        run_id = persist_pipeline_result(
            result,
            store,
            source_type="synthetic_fixture",
            source_ref="data/fixtures",
        )
        snapshot = store.snapshot(run_id)
        assert snapshot["post_count"] == 5
        assert snapshot["commenter_relationship_count"] == 11
        assert snapshot["profile_count"] == 6
        assert snapshot["evidence_count"] > 0
        assert snapshot["completeness"]["captured_relationships"] == 11
