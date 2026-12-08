# SchoolSignal Demo

This script is designed for a 5–10 minute walkthrough. It uses the bundled fixture unless an authorised CSV/JSON source has been supplied. The fixture is synthetic, uses obvious `DEMO` names and `example.com` URLs, and contains no real LinkedIn people or employment histories.

## Before the demo

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
```

Start the dashboard:

```powershell
streamlit run app.py
```

For the bundled synthetic fixture, select **Synthetic demo fixture** and keep **Use offline demo embeddings** enabled. The offline encoder is only for the labeled fixture/demo path. With an authorised profile import, leave that option unchecked so the cached CPU Sentence Transformer model is used.

## 8-minute talk track

### 0:00–0:45 — Problem and access boundary

“The tool starts with a phrase such as `K12 B2B Sales`, finds recent relevant posts in a supplied source, traces commenters, analyzes professional context, and ranks profiles. This MVP is import-first. It does not scrape LinkedIn or bypass authentication. The screen will show synthetic fixture status; production use requires an authorised API, licensed provider, or user-supplied export.”

### 0:45–1:30 — Phrase and source

Enter `K12 B2B Sales`. Show the source selector and the synthetic-data notice. Explain that the same screen accepts authorised posts and commenter relationship CSV/JSON files with the documented schema.

### 1:30–2:30 — Post discovery

Click **Run discovery**. Show the recent-post table with URL, author, date, and snippet. Point out the warning if fewer than five qualifying posts are supplied: the system reports the short source instead of inventing posts.

### 2:30–3:30 — Commenter extraction and traceability

Show the unique commenter count. Explain that rows are filtered to selected post IDs, duplicate valid profile URLs are merged, and each profile retains `post_ids` and `post_urls`. Missing profile URLs are not merged by name.

### 3:30–5:00 — Semantic analysis

Open a ranked profile detail. Explain that the analyzer combines supplied role, organization, location, headline, about, and experience fields; embeds that text and eight school-ecosystem descriptions; and calculates cosine similarity. The displayed indicators are inferences, while the evidence list remains the observed imported fields.

### 5:00–6:15 — Ranking

Explain the weighted score: 50% semantic similarity, 30% ecosystem evidence, and 20% engagement coverage. Show the explanation sentence with each component, weight, observed-field count, and distinct supplied post count. Emphasize that the score prioritizes review; it is not a conversion probability.

### 6:15–7:00 — Downloads

Open **Export** and download ranked profiles, selected posts, relationships, evidence, completeness, and the full JSON payload. Explain that CSV keeps review-friendly flat rows while JSON preserves posts, relationships, profiles, analyses, warnings, and arrays without flattening. Open **Data Controls** to show the local SQLite run ledger; deletion is confirmation-gated and affects only the selected local run.

### 7:00–8:00 — CLI parity

Run the same workflow from a terminal:

```powershell
python cli.py `
  --phrase "K12 B2B Sales" `
  --posts data/fixtures/demo_posts.csv `
  --commenters data/fixtures/demo_commenters.csv `
  --format both `
  --output-dir exports/demo `
  --mock-embeddings `
  --db exports/demo.sqlite3
```

Show the selected-post count, commenter count, warning, SQLite run ID, and created files. Use `--no-persist` when a stateless export is preferred. Explain that CLI and Streamlit call the same `PipelineResult` pipeline, so validation and ranking do not diverge between interfaces.

### 8:00–8:30 — Production path and limitations

“To move beyond the demo, connect an authorised source adapter or import compliant provider data, evaluate thresholds and weights on labeled examples, and apply retention and consent rules. The repository currently has no connected live LinkedIn source, so no result should be described as live LinkedIn discovery.”

## Backup proof points

- Full checks: `python -m pytest -q`.
- Syntax checks: `python -m compileall -q src tests app.py cli.py`.
- CLI help: `python cli.py --help`.
- Fixture provenance: `data/fixtures/` and the dashboard synthetic-data notice.
