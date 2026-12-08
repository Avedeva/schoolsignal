# Technical Note: SchoolSignal

## Scope and access path

The project uses an import-first access model. It will process user-uploaded CSV/JSON, manually supplied post URLs with authorised post/commenter records, or a future approved API/licensed-provider adapter. It does not automate LinkedIn browsing or bypass access controls. Imported and synthetic data must be labeled by provenance. A result is only as complete as its supplied source.

The current repository includes the local MVP: CSV/JSON ingestion, schema validation, normalization, semantic post selection, a manual URL lane that never fetches LinkedIn, commenter/post traceability, SQLite run storage, lazy CPU Sentence Transformer embeddings, eight-category professional-context classification, configurable weighted scoring, evidence-based explanations, a shared pipeline, a polished Streamlit UI, a CLI, and separate profile/post/relationship/evidence/completeness CSV plus lossless JSON exports.

## Architecture

The pipeline has six stages: phrase input, discovery of up to five relevant recent posts from the supplied data, extraction of the supplied commenter/post relationships, profile-text analysis, score calculation, and traceable result/export generation. `pipeline.py` is shared by both Streamlit and CLI entry points. See `src/edxso_discovery/schemas.py` for the row contracts and `config.py` for shared parameters.

## AI/ML and ranking plan

The model is `sentence-transformers/all-MiniLM-L6-v2`, loaded lazily on CPU and cached by Streamlit after first use. It embeds the available role, organization, location, headline, about text, and experience summary and compares that vector with descriptions of eight target school ecosystem categories. The same encoder scores post snippets against the phrase before the five newest positive matches are retained. Cosine similarity provides semantic evidence beyond exact keyword matching. Categories remain inferences; the input fields remain the observed evidence. The analyzer returns all eight comparisons, the strongest categories, threshold indicators, and an explanation containing the supplied evidence.

The score is 50% semantic similarity, 30% ecosystem evidence, and 20% engagement coverage by default. Each component is scaled to 0–100; engagement coverage is `min(100, distinct supplied posts / 3 × 100)`. Ecosystem evidence is the product of matched-category coverage (`matched / 3`) and observed-field coverage (`fields / 4`), each capped at 1, then multiplied by 100. The weights are configurable but must sum to 1. Scores express heuristic relevance for review, not probability of conversion or guaranteed outreach success.

Fixture evaluation is intentionally separate from model training. Gold labels record which synthetic posts are relevant and which broad categories apply to synthetic profiles. The harness reports post precision/recall@5, commenter coverage, duplicate rate, ranking precision@3, and explanation evidence coverage, with regression thresholds enforced by the CLI `--evaluate` flag.

## Traceability and limitations

Each commenter/post relationship is retained so a ranked person can be traced to the supplied post URLs. People with a valid LinkedIn profile URL can be deduplicated using its normalized form. Missing URLs or profile fields stay unknown; records with insufficient identity information must not be silently merged. The system cannot establish that an imported commenter list is complete.

The included fixtures are synthetic placeholders with `DEMO` names and `example.com` URLs, no LinkedIn links, and no employment-history claims. They exist only to demonstrate the import shape and post relationship format.

## Privacy and production path

Store only professional fields needed for the outreach use case, document source and collection date, and apply a retention and consent process appropriate to applicable data-protection rules. For production, integrate only an official API where permitted or a licensed/compliant provider. Keep provider credentials outside source control and make source provenance visible in the UI and export.

## Setup and deployment

Python 3.11+ and pinned dependencies are listed in `requirements.txt`. Run locally with `streamlit run app.py` or use `python cli.py --help`. The public source is [Avedeva/schoolsignal](https://github.com/Avedeva/schoolsignal). A temporary Cloudflare quick tunnel can expose the verified local app, but it has no uptime guarantee; a durable Streamlit Community Cloud deployment still requires an interactive account connection. Real model analysis requires Sentence Transformer weights, while the labeled offline mode is only for fixtures/tests.

## Phase 6 verification and demo

The repository verification commands are:

```powershell
ruff check .
python -m pytest -q
python -m compileall -q src tests app.py cli.py
python cli.py --help
```

The interface integration tests run the CLI in a subprocess with the synthetic fixture, check persistence and stateless exports, and use Streamlit AppTest to exercise every dashboard screen without requiring a browser session. The 5–10 minute walkthrough is documented in [docs/demo_script.md](demo_script.md).

The project does not claim live LinkedIn integration. Any live-looking result must come from an authorised import, official API access where permitted, or a clearly labeled compliant provider. The bundled fixture is synthetic. See [docs/DEPLOYMENT.md](DEPLOYMENT.md) for the no-payment Streamlit Cloud handoff.
