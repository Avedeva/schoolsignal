# SchoolSignal

SchoolSignal is an import-first application for discovering and ranking professionals who may be relevant to school ecosystem outreach. The default search phrase is **K12 B2B Sales**.

## Data access and current status

This repository does not scrape LinkedIn or claim live search access. LinkedIn phrase search and commenter retrieval require an authorised source. The app accepts user-supplied CSV or JSON files, manually supplied post URLs with authorised commenter data, or a licensed provider/API added behind a source adapter. The bundled fixtures are synthetic placeholders with clearly labeled `DEMO ...` names and `example.com` URLs, not LinkedIn posts or people, and must not be used for outreach.

This checkout contains the local MVP: typed schemas, CSV/JSON ingestion, validation, normalization, semantic five-post selection, a no-fetch manual URL lane, commenter deduplication with traceability, lazy CPU Sentence Transformers embeddings, eight-category professional-context classification, configurable weighted ranking with evidence quality, SQLite run storage, a SchoolSignal Streamlit dashboard, a CLI, and separate profile/post/relationship/evidence/completeness exports.

## Planned architecture

- `src/edxso_discovery/ingestion.py` — CSV/JSON loading and validation (implemented in Phase 2).
- `src/edxso_discovery/processing.py` — URL/date normalization, candidate post selection, and commenter deduplication (implemented in Phase 2).
- `src/edxso_discovery/analysis.py` — lazy Sentence Transformers embeddings and professional-context classification (implemented in Phase 3).
- `src/edxso_discovery/ranking.py` — configurable weighted score calculation, deterministic ranking, and explanations (implemented in Phase 4).
- `src/edxso_discovery/storage.py` — run-scoped SQLite persistence, provenance, evidence, and completeness records.
- `src/edxso_discovery/evaluation.py` — fixture/gold-label quality metrics and regression thresholds.
- `src/edxso_discovery/pipeline.py` — shared orchestration for all six workflow stages.
- `src/edxso_discovery/exports.py` — ranked-profile, post, relationship, evidence, completeness CSVs and lossless JSON.
- `app.py` and `cli.py` — SchoolSignal Streamlit and command-line entry points.

## Setup

Requires Python 3.11 or later.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Launch the dashboard with `streamlit run app.py`. The real embedding model is loaded lazily and may need an internet connection on first use to download its public weights. For offline synthetic testing, enable the clearly labeled offline demo mode in the dashboard or pass `--mock-embeddings` to the CLI.

## Foundation checks

Run the project checks with `python -m pytest -q`. The interface tests use offline demo embeddings and do not download model weights.

For a complete walkthrough, see [docs/demo_script.md](docs/demo_script.md). The script covers the dashboard, CLI parity, traceability, ranking explanations, downloads, and the authorised-source limitation.

## CLI usage

```powershell
python cli.py `
  --phrase "K12 B2B Sales" `
  --posts data/fixtures/demo_posts.csv `
  --commenters data/fixtures/demo_commenters.csv `
  --format both `
  --output-dir exports/demo `
  --mock-embeddings
```

`--mock-embeddings` is an explicit offline mode for synthetic fixtures and tests. Omit it for real semantic analysis with the configured Sentence Transformer model and an authorised source.

Every CLI run is saved to `data/schoolsignal.sqlite3` by default. Use `--db path/to/runs.sqlite3` to choose another local store or `--no-persist` for a stateless export-only run. The dashboard exposes the same local run list and a confirmation-gated delete control under **Data Controls**.

## Input schemas

Posts use `post_id`, `post_url`, `author_name`, `published_at`, `snippet`, and `source_type`. Commenter files use one row per commenter/post relationship and include `post_id`, `name`, `profile_url`, `current_role`, `organization`, `location`, `headline`, `about`, and `experience_summary`. Missing values should remain blank. Optional `fixture_id` is reserved for deterministic synthetic test rows and is not a substitute for a real LinkedIn profile URL.

See `src/edxso_discovery/schemas.py` and `data/fixtures/` for the initial schema and clearly labeled examples.

## AI and ranking plan

The classifier compares supplied profile text with eight school ecosystem descriptions using `sentence-transformers/all-MiniLM-L6-v2` embeddings and cosine similarity. Exact keywords are not the sole classifier. Observed profile fields become deterministic evidence records; inferred category labels never become evidence, and ranked explanations reference evidence IDs. The relevance score is:

`0.50 × semantic similarity + 0.30 × ecosystem evidence + 0.20 × engagement coverage`

Each component is scaled from 0–100. Engagement coverage is `min(100, distinct supplied posts commented on / 3 × 100)`. These are heuristic relevance scores, not conversion probabilities. The model, weights, and categories are recorded in `src/edxso_discovery/config.py`.

## Privacy and limitations

Import only data you are authorised to access. Keep only fields needed to assess professional relevance and preserve the supplied source and post relationships. Use a retention period and outreach practices that meet applicable data-protection requirements. Missing information stays unknown; inferred categories must be distinguishable from observed profile text. The tool will report the coverage of the supplied dataset and will not claim that it contains every commenter.

## Deployment

The dashboard is locally runnable with `streamlit run app.py`. A deployment-ready `.streamlit/config.toml` and `runtime.txt` are included. The public source repository is [Avedeva/schoolsignal](https://github.com/Avedeva/schoolsignal). A temporary verified preview tunnel is available during the current run; it is not a durable production deployment. Streamlit Community Cloud still requires an interactive account connection. No real LinkedIn data or credentials are needed for the synthetic fixture.

Before deployment, run `ruff check .`, `python -m pytest -q`, `python -m compileall -q src tests app.py cli.py`, and a CLI smoke run with an authorised or clearly labeled test source. See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). This repository has no connected live LinkedIn integration.


