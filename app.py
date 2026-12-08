"""SchoolSignal Streamlit dashboard.

The dashboard is deliberately a thin view over the shared import-first pipeline;
the CLI and tests use the same orchestration and export functions.
"""

from __future__ import annotations

import sys
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edxso_discovery.analysis import OfflineDemoEncoder, SentenceTransformerEncoder  # noqa: E402
from edxso_discovery.config import DEFAULT_PHRASE, TARGET_CATEGORIES  # noqa: E402
from edxso_discovery.ingestion import load_commenters  # noqa: E402
from edxso_discovery.manual import manual_post_records  # noqa: E402
from edxso_discovery.exports import (  # noqa: E402
    export_csv,
    export_completeness_csv,
    export_evidence_csv,
    export_json,
    export_posts_csv,
    export_relationships_csv,
)
from edxso_discovery.pipeline import (  # noqa: E402
    PipelineResult,
    run_pipeline,
    run_pipeline_from_files,
)
from edxso_discovery.storage import SQLiteStore, persist_pipeline_result  # noqa: E402


FIXTURE_POSTS = ROOT / "data" / "fixtures" / "demo_posts.csv"
FIXTURE_COMMENTERS = ROOT / "data" / "fixtures" / "demo_commenters.csv"
MAX_UPLOAD_BYTES = 5_000_000
DB_PATH = ROOT / "data" / "schoolsignal.sqlite3"


def run_fixture_demo(*, offline_embeddings: bool = True) -> PipelineResult:
    """Run the clearly labeled bundled synthetic fixture through the shared pipeline."""

    return run_pipeline_from_files(
        DEFAULT_PHRASE,
        posts_path=FIXTURE_POSTS,
        commenters_path=FIXTURE_COMMENTERS,
        encoder=OfflineDemoEncoder() if offline_embeddings else None,
    )


def _save_upload(uploaded_file: Any, suffix: str) -> Path:
    """Persist one upload for the shared ingestion layer, with a small safety cap."""

    import tempfile

    payload = uploaded_file.getvalue()
    if len(payload) > MAX_UPLOAD_BYTES:
        raise ValueError("Uploaded files must be smaller than 5 MB")
    handle = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        handle.write(payload)
    finally:
        handle.close()
    return Path(handle.name)


def _post_rows(result: PipelineResult) -> list[dict[str, Any]]:
    return [
        {
            "Post": post.get("post_id", ""),
            "URL": post.get("post_url", ""),
            "Author": post.get("author_name", ""),
            "Date": post.get("published_at", ""),
            "Relevance": post.get("relevance_score", ""),
            "Snippet": post.get("snippet", ""),
            "Source": post.get("source_type", ""),
        }
        for post in result.selected_posts
    ]


def _profile_rows(result: PipelineResult) -> list[dict[str, Any]]:
    return [
        {
            "Rank": profile["rank"],
            "Name": profile["name"],
            "Profile URL": profile["profile_url"],
            "Role": profile["current_role"],
            "Organisation": profile["organization"],
            "Location": profile["location"],
            "Score": profile["final_score"],
            "Evidence quality": profile["evidence_quality"],
            "Indicators": ", ".join(profile["ecosystem_indicators"]),
            "Posts": profile["engagement_count"],
            "Explanation": profile["explanation"],
        }
        for profile in result.ranked_profiles
    ]


def _traceability_rows(result: PipelineResult) -> list[dict[str, Any]]:
    post_urls = {post["post_id"]: post["post_url"] for post in result.selected_posts}
    rows: list[dict[str, Any]] = []
    for profile in result.ranked_profiles:
        for post_id in profile.get("post_ids", []):
            rows.append(
                {
                    "Rank": profile["rank"],
                    "Name": profile["name"],
                    "Profile URL": profile["profile_url"],
                    "Post ID": post_id,
                    "Post URL": post_urls.get(post_id, ""),
                }
            )
    return rows


def _render_overview(st: Any, result: PipelineResult | None) -> None:
    st.title("SchoolSignal")
    st.subheader("AI-powered school ecosystem intelligence")
    st.write("Turn an authorised post/commenter import into a review-ready view of school-network professionals.")
    if result is None:
        st.info("No run yet. Open Discovery, choose a source, and run the pipeline.")
        return
    st.caption(f"Phrase: **{result.phrase}** · Source provenance is shown on every post.")
    cols = st.columns(4)
    cols[0].metric("Selected posts", len(result.selected_posts))
    cols[1].metric("Unique commenters", len(result.profiles))
    cols[2].metric("Ranked profiles", len(result.ranked_profiles))
    cols[3].metric("Top score", f"{result.ranked_profiles[0]['final_score']:.1f}" if result.ranked_profiles else "—")
    st.metric("Source coverage", f"{result.completeness['coverage_pct']:.1f}%")
    last_run = st.session_state.get("last_run_at")
    if last_run:
        st.caption(f"Last run: {last_run}")
    if result.warning:
        st.warning(result.warning)


def _render_discovery(st: Any, store: SQLiteStore) -> None:
    st.title("Discovery")
    st.write("Start with a phrase, then select an authorised import or the bundled synthetic fixture.")
    phrase = st.text_input("Search phrase", value=st.session_state.get("phrase", DEFAULT_PHRASE))
    st.session_state["phrase"] = phrase
    source = st.radio(
        "Data source",
        ("Synthetic demo fixture", "Authorised CSV/JSON upload", "Manual URL submission"),
        horizontal=True,
    )
    offline = st.checkbox("Use offline demo embeddings (fixture/tests only)", value=source == "Synthetic demo fixture", help="Production analysis uses Sentence Transformers on CPU and is cached after first load.")
    posts_path: Path | None = None
    commenters_path: Path | None = None
    posts_file: Any | None = None
    commenters_file: Any | None = None
    manual_text = ""
    if source == "Synthetic demo fixture":
        st.info("DEMO DATA · synthetic names and example.com URLs · not LinkedIn data")
        posts_path, commenters_path = FIXTURE_POSTS, FIXTURE_COMMENTERS
    elif source == "Authorised CSV/JSON upload":
        posts_file = st.file_uploader("Posts file", type=("csv", "json"), key="posts-upload")
        commenters_file = st.file_uploader("Commenter relationships file", type=("csv", "json"), key="commenters-upload")
    else:
        st.info("Manual lane: paste user-supplied metadata rows as a JSON list. SchoolSignal never fetches these URLs.")
        manual_text = st.text_area(
            "Manual post rows (JSON)",
            placeholder='[{"post_url":"https://www.linkedin.com/posts/...", "published_at":"2026-12-01", "author_name":"", "snippet":""}]',
            height=160,
        )
        commenters_file = st.file_uploader("Commenter relationships file", type=("csv", "json"), key="manual-commenters-upload")
    can_run = (
        bool(posts_path and commenters_path)
        or bool(posts_file and commenters_file)
        or bool(manual_text.strip() and commenters_file)
    )
    if st.button("Run discovery", type="primary", disabled=not can_run, use_container_width=True):
        temporary_paths: list[Path] = []
        try:
            if source == "Authorised CSV/JSON upload":
                posts_path = _save_upload(posts_file, Path(posts_file.name).suffix)
                commenters_path = _save_upload(commenters_file, Path(commenters_file.name).suffix)
                temporary_paths.extend((posts_path, commenters_path))
            elif source == "Manual URL submission":
                commenters_path = _save_upload(commenters_file, Path(commenters_file.name).suffix)
                temporary_paths.append(commenters_path)
            if not phrase.strip():
                raise ValueError("Search phrase cannot be blank")
            if offline:
                encoder: Any = OfflineDemoEncoder()
            else:
                @st.cache_resource(show_spinner=False)
                def get_cached_encoder() -> SentenceTransformerEncoder:
                    return SentenceTransformerEncoder()
                encoder = get_cached_encoder()
            progress = st.progress(0, text="Validating source files…")
            with st.spinner("Selecting posts, analysing profiles, and ranking results…"):
                progress.progress(35, text="Selecting semantically relevant posts…")
                if source == "Manual URL submission":
                    entries = json.loads(manual_text)
                    manual_posts = manual_post_records(entries)
                    result = run_pipeline(
                        phrase,
                        manual_posts,
                        load_commenters(commenters_path),
                        encoder=encoder,
                    )
                    source_type = "manual_url"
                    source_ref = "user_supplied_manual_rows"
                else:
                    result = run_pipeline_from_files(
                        phrase,
                        posts_path=posts_path,
                        commenters_path=commenters_path,
                        encoder=encoder,
                    )
                    source_type = "synthetic_fixture" if source == "Synthetic demo fixture" else "authorised_import"
                    source_ref = str(posts_path)
                progress.progress(100, text="Complete")
            run_id = persist_pipeline_result(
                result,
                store,
                source_type=source_type,
                source_ref=source_ref,
            )
            st.session_state["pipeline_result"] = result
            st.session_state["run_id"] = run_id
            st.session_state["last_run_at"] = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
            st.success("SchoolSignal run complete. Use the navigation to inspect the evidence.")
        except (OSError, RuntimeError, ValueError) as exc:
            st.error(f"Run failed: {exc}")
        finally:
            for path in temporary_paths:
                path.unlink(missing_ok=True)
    result = st.session_state.get("pipeline_result")
    if result is not None:
        if result.warning:
            st.warning(result.warning)
        st.subheader("Recent relevant posts")
        st.dataframe(
            _post_rows(result),
            use_container_width=True,
            hide_index=True,
            column_config={"URL": st.column_config.LinkColumn("URL")},
        )


def _render_ranked_profiles(st: Any, result: PipelineResult | None) -> None:
    st.title("Ranked Profiles")
    if result is None:
        st.info("Run Discovery first.")
        return
    categories = sorted({indicator for row in result.ranked_profiles for indicator in row["ecosystem_indicators"]})
    selected_categories = st.multiselect("Filter by indicator", categories)
    min_score = st.slider("Minimum final score", 0, 100, 0)
    multiple_school = st.checkbox("Show people with multi-post evidence only")
    rows = [row for row in _profile_rows(result) if row["Score"] >= min_score and (not selected_categories or any(category in row["Indicators"] for category in selected_categories)) and (not multiple_school or row["Posts"] > 1)]
    st.dataframe(rows, use_container_width=True, hide_index=True, column_config={"Profile URL": st.column_config.LinkColumn("Profile URL")})
    st.caption("Scores are prioritisation heuristics, not probabilities or endorsements.")


def _render_profile_details(st: Any, result: PipelineResult | None) -> None:
    st.title("Profile Details")
    if result is None or not result.ranked_profiles:
        st.info("Run Discovery first.")
        return
    choices = {f"#{row['rank']} {row['name']}": row for row in result.ranked_profiles}
    selected = st.selectbox("Choose a profile", list(choices))
    row = choices[selected]
    st.markdown(f"### {row['name']}")
    if row["profile_url"]:
        st.link_button("Open supplied profile URL", row["profile_url"])
    st.write({"Role": row["current_role"], "Organisation": row["organization"], "Location": row["location"]})
    st.metric("Final relevance", f"{row['final_score']:.2f}/100")
    st.write(row["explanation"])
    st.write("Strongest categories", row["strongest_categories"])
    st.write("Observed post IDs", row["post_ids"])
    st.write("Evidence IDs", row["evidence_ids"])
    st.write("Observed evidence fields", {"headline": row["headline"], "about": row["about"], "experience": row["experience_summary"]})


def _render_traceability(st: Any, result: PipelineResult | None) -> None:
    st.title("Post Traceability")
    if result is None:
        st.info("Run Discovery first.")
        return
    st.write("Every row below is one supplied commenter-to-post relationship after profile deduplication.")
    st.dataframe(_traceability_rows(result), use_container_width=True, hide_index=True, column_config={"Profile URL": st.column_config.LinkColumn("Profile URL"), "Post URL": st.column_config.LinkColumn("Post URL")})


def _render_export(st: Any, result: PipelineResult | None) -> None:
    st.title("Export")
    if result is None:
        st.info("Run Discovery first.")
        return
    st.write("Download ranked profiles, selected posts, relationships, or the complete JSON payload.")
    columns = st.columns(6)
    columns[0].download_button("Ranked profiles CSV", export_csv(result), "schoolsignal_profiles.csv", "text/csv", use_container_width=True)
    columns[1].download_button("Posts CSV", export_posts_csv(result), "schoolsignal_posts.csv", "text/csv", use_container_width=True)
    columns[2].download_button("Relationships CSV", export_relationships_csv(result), "schoolsignal_relationships.csv", "text/csv", use_container_width=True)
    columns[3].download_button("Full JSON", export_json(result), "schoolsignal_results.json", "application/json", use_container_width=True)
    columns[4].download_button("Evidence CSV", export_evidence_csv(result), "schoolsignal_evidence.csv", "text/csv", use_container_width=True)
    columns[5].download_button("Completeness CSV", export_completeness_csv(result), "schoolsignal_completeness.csv", "text/csv", use_container_width=True)


def _render_data_controls(st: Any, store: SQLiteStore) -> None:
    st.title("Data Controls")
    st.write("Runs are stored locally in SQLite. Delete only runs you no longer need; this does not affect the source files.")
    runs = store.list_runs()
    if not runs:
        st.info("No persisted runs yet.")
        return
    st.dataframe(runs, use_container_width=True, hide_index=True)
    options = {f"{row['started_at']} · {row['phrase']} · {row['run_id']}": row["run_id"] for row in runs}
    selected = st.selectbox("Run to delete", list(options))
    confirm = st.checkbox("I understand this permanently deletes the selected local run")
    if st.button("Delete selected run", type="secondary", disabled=not confirm):
        store.delete_run(options[selected])
        if st.session_state.get("run_id") == options[selected]:
            st.session_state.pop("pipeline_result", None)
            st.session_state.pop("run_id", None)
        st.success("Run deleted")


def _render_methodology(st: Any) -> None:
    st.title("Methodology")
    st.write("SchoolSignal is an import-first decision-support tool. It does not bypass LinkedIn access controls and does not claim that a supplied commenter list is complete.")
    st.markdown("""
**1 · Post selection.** The phrase and each supplied post snippet are embedded together. Cosine similarity is mapped to 0–100; the five highest-scoring recent positive matches are retained.

**2 · Commenter deduplication.** Relationships are grouped by a normalized profile URL. Missing URLs are kept as separate records unless the supplied identity is unambiguous, preventing accidental merges.

**3 · Professional classification.** A cached CPU Sentence Transformer compares available role, organisation, location, headline, about, and experience text with eight school-ecosystem category descriptions. Results expose the observed evidence and strongest category indicators.

**4 · Ranking.** Final score = 50% semantic similarity + 30% ecosystem evidence + 20% engagement coverage. Evidence quality is shown separately as a completeness signal; weights are configurable in the Python API.

**5 · Responsible use.** Treat inferred categories as review cues, not facts. Keep provenance, retention, consent, and provider terms documented for any production source.
""")
    st.subheader("Configured target categories")
    for key, description in TARGET_CATEGORIES:
        st.write(f"**{key.replace('_', ' ').title()}** — {description}")


def main() -> None:
    try:
        import streamlit as st
    except ImportError as exc:  # pragma: no cover - depends on optional UI install
        raise RuntimeError("Streamlit is required; install the pinned requirements first") from exc

    st.set_page_config(page_title="SchoolSignal", page_icon="🎓", layout="wide", initial_sidebar_state="expanded")
    st.markdown("""
    <style>
    .stApp { background: #f7faf9; }
    [data-testid="stSidebar"] { background: #eef7f2; }
    .block-container { max-width: 1400px; padding-top: 2rem; }
    h1, h2, h3 { color: #123b36; }
    </style>
    """, unsafe_allow_html=True)
    @st.cache_resource(show_spinner=False)
    def get_store() -> SQLiteStore:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        return SQLiteStore(DB_PATH)

    store = get_store()
    result = st.session_state.get("pipeline_result")
    with st.sidebar:
        st.markdown("# 🎓 SchoolSignal")
        st.caption("AI-powered school ecosystem intelligence")
        page = st.radio("Navigate", ("Overview", "Discovery", "Ranked Profiles", "Profile Details", "Post Traceability", "Export", "Data Controls", "Methodology"))
        st.divider()
        st.caption("Data access: authorised imports or clearly labeled synthetic fixtures")
    if page == "Overview":
        _render_overview(st, result)
    elif page == "Discovery":
        _render_discovery(st, store)
    elif page == "Ranked Profiles":
        _render_ranked_profiles(st, result)
    elif page == "Profile Details":
        _render_profile_details(st, result)
    elif page == "Post Traceability":
        _render_traceability(st, result)
    elif page == "Export":
        _render_export(st, result)
    elif page == "Data Controls":
        _render_data_controls(st, store)
    else:
        _render_methodology(st)


if __name__ == "__main__":
    main()
