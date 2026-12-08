# SchoolSignal

[Open the live Streamlit app](https://schoolsignal-7kxnfmebfpfdgvzylnegh8.streamlit.app/)

## What it is

SchoolSignal is an import-first Streamlit and CLI tool for discovering and ranking
professionals who may be relevant to school-ecosystem outreach. It accepts
authorised post/commenter exports, user-supplied post metadata, or the bundled
synthetic fixture. It does not scrape LinkedIn, log in to LinkedIn, bypass access
controls, or fetch pasted URLs.

The bundled fixture is synthetic demo data: names use `DEMO` labels and links use
`example.com`. It is not real LinkedIn data and must not be used for outreach.

## What it does

Given a phrase such as `K12 B2B Sales`, SchoolSignal:

1. validates and normalizes the supplied post and commenter data;
2. semantically selects up to five recent, relevant posts;
3. keeps every commenter-to-post relationship and deduplicates profiles by valid
   normalized profile URL;
4. compares supplied professional context with school-ecosystem categories using
   Sentence Transformer embeddings;
5. ranks profiles with an explainable weighted score; and
6. shows traceable results with evidence, source coverage, and downloadable CSV/JSON.

The score is a review-prioritisation heuristic, not a probability or endorsement.
Observed profile fields remain separate from inferred category labels. Results can
also be stored in a local SQLite run ledger and removed from the dashboard's
**Data Controls** page.

The Streamlit dashboard provides phrase input, source selection, post discovery,
ranked profiles, profile explanations, post traceability, exports, data controls,
and methodology. The CLI runs the same shared pipeline.

## Local setup

Requires Python 3.11 or newer.

```powershell
git clone https://github.com/Avedeva/schoolsignal.git
cd schoolsignal
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Start the dashboard:

```powershell
streamlit run app.py
```

For the synthetic fixture, select **Synthetic demo fixture** and keep offline
embeddings enabled. Real analysis uses
`sentence-transformers/all-MiniLM-L6-v2` and may download model weights the first
time it runs.

Run the CLI with the synthetic fixture:

```powershell
python cli.py `
  --phrase "K12 B2B Sales" `
  --posts data/fixtures/demo_posts.csv `
  --commenters data/fixtures/demo_commenters.csv `
  --format both `
  --output-dir exports/demo `
  --mock-embeddings
```

CLI runs are saved to `data/schoolsignal.sqlite3` by default. Use `--db
path/to/runs.sqlite3` to choose another local database or `--no-persist` for an
export-only run.

For development checks:

```powershell
python -m pip install -r requirements-dev.txt
ruff check .
python -m pytest -q
python -m compileall -q src tests app.py cli.py
```

Authorised import files use these fields:

- Posts: `post_id`, `post_url`, `author_name`, `published_at`, `snippet`,
  `source_type`
- Commenter relationships: `post_id`, `name`, `profile_url`, `current_role`,
  `organization`, `location`, `headline`, `about`, `experience_summary`
