import csv
import json
import subprocess
import sys

from app import main, run_fixture_demo
from edxso_discovery.analysis import OfflineDemoEncoder
from edxso_discovery.exports import (
    export_csv,
    export_json,
    export_posts_csv,
    export_relationships_csv,
    write_exports,
)
from edxso_discovery.pipeline import run_pipeline


PROJECT_ROOT = __import__("pathlib").Path(__file__).resolve().parents[1]


def test_streamlit_entrypoint_is_exposed_without_importing_streamlit_at_module_load() -> None:
    assert callable(main)


def test_streamlit_app_navigates_and_runs_fixture() -> None:
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(PROJECT_ROOT / "app.py")).run()
    assert app.title[0].value == "SchoolSignal"
    app.radio[0].set_value("Discovery").run()
    app.button[0].click().run(timeout=10)
    assert app.success
    assert not app.error
    assert app.dataframe


def test_streamlit_fixture_run_renders_every_screen_without_errors() -> None:
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(str(PROJECT_ROOT / "app.py")).run()
    app.radio[0].set_value("Discovery").run(timeout=10)
    app.button[0].click().run(timeout=10)
    assert not app.error
    for page in (
        "Overview",
        "Ranked Profiles",
        "Profile Details",
        "Post Traceability",
        "Export",
        "Data Controls",
        "Methodology",
    ):
        navigation = next(widget for widget in app.radio if widget.label == "Navigate")
        navigation.set_value(page).run(timeout=10)
        assert not app.error, page
        expected_title = "SchoolSignal" if page == "Overview" else page
        assert app.title and app.title[0].value == expected_title


def test_shared_pipeline_and_streamlit_demo_helper_produce_traceable_result() -> None:
    result = run_fixture_demo()

    assert result.phrase == "K12 B2B Sales"
    assert len(result.selected_posts) == 5
    assert result.warning is None
    assert len(result.profiles) == 6
    assert len(result.ranked_profiles) == 6
    assert result.completeness["captured_relationships"] == 11
    assert result.completeness["coverage_pct"] == 100.0
    assert any(row["name"] == "DEMO ALICE ADVISOR" for row in result.ranked_profiles)


def test_shared_pipeline_connects_analysis_and_ranking_for_a_supplied_profile() -> None:
    posts = [
        {
            "post_id": "p1",
            "post_url": "linkedin.com/posts/example",
            "author_name": "Author",
            "published_at": "2026-12-01",
            "snippet": "K12 B2B Sales",
            "source_type": "authorised_import",
        }
    ]
    commenters = [
        {
            "post_id": "p1",
            "name": "Advisor",
            "profile_url": "linkedin.com/in/advisor",
            "current_role": "Education advisor",
            "organization": "Example Org",
            "location": "Delhi",
            "headline": "School ecosystem professional",
            "about": "",
            "experience_summary": "",
        }
    ]

    result = run_pipeline(
        "K12 B2B Sales",
        posts,
        commenters,
        encoder=OfflineDemoEncoder(),
    )

    assert len(result.selected_posts) == 1
    assert result.ranked_profiles[0]["semantic_similarity"] == 100.0
    assert result.ranked_profiles[0]["final_score"] > 0
    assert result.ranked_profiles[0]["post_ids"] == ["p1"]


def test_csv_json_exports_and_file_writer(tmp_path) -> None:
    result = run_fixture_demo()
    csv_text = export_csv(result)
    json_text = export_json(result)
    csv_rows = list(csv.DictReader(csv_text.splitlines()))
    assert len(csv_rows) == 6
    assert json.loads(csv_rows[0]["post_ids"])
    payload = json.loads(json_text)
    assert payload["phrase"] == "K12 B2B Sales"
    assert len(payload["posts"]) == 5
    assert len(payload["relationships"]) == 11
    assert len(payload["profiles"]) == 6
    assert payload["completeness"]["captured_relationships"] == 11
    assert len(list(csv.DictReader(export_posts_csv(result).splitlines()))) == 5
    relationship_rows = list(csv.DictReader(export_relationships_csv(result).splitlines()))
    assert len(relationship_rows) == 11
    assert {row["post_id"] for row in relationship_rows} == {f"DEMO-P0{i}" for i in range(1, 6)}

    paths = write_exports(result, tmp_path, export_format="both")
    assert set(paths) == {
        "csv",
        "posts_csv",
        "relationships_csv",
        "evidence_csv",
        "completeness_csv",
        "json",
    }
    assert all(path.exists() for path in paths.values())


def test_cli_writes_both_exports_for_fixture(tmp_path) -> None:
    command = [
        sys.executable,
        str(PROJECT_ROOT / "cli.py"),
        "--phrase",
        "K12 B2B Sales",
        "--posts",
        str(PROJECT_ROOT / "data" / "fixtures" / "demo_posts.csv"),
        "--commenters",
        str(PROJECT_ROOT / "data" / "fixtures" / "demo_commenters.csv"),
        "--format",
        "both",
        "--output-dir",
        str(tmp_path),
        "--mock-embeddings",
        "--no-persist",
    ]
    completed = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert "Selected posts: 5" in completed.stdout
    assert (tmp_path / "school_influencer_results.csv").exists()
    assert (tmp_path / "school_influencer_results.json").exists()


def test_cli_persists_run_and_can_be_disabled(tmp_path) -> None:
    db_path = tmp_path / "runs.sqlite3"
    command = [
        sys.executable,
        str(PROJECT_ROOT / "cli.py"),
        "--posts",
        str(PROJECT_ROOT / "data" / "fixtures" / "demo_posts.csv"),
        "--commenters",
        str(PROJECT_ROOT / "data" / "fixtures" / "demo_commenters.csv"),
        "--output-dir",
        str(tmp_path / "exports"),
        "--db",
        str(db_path),
        "--mock-embeddings",
    ]
    completed = subprocess.run(command, cwd=PROJECT_ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert "SQLite run:" in completed.stdout
    assert db_path.exists()

    stateless = subprocess.run(
        [*command, "--no-persist", "--output-dir", str(tmp_path / "stateless")],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    assert stateless.returncode == 0, stateless.stderr
    assert "SQLite run:" not in stateless.stdout
