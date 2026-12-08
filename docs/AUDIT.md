# SchoolSignal submission audit

Date: 2026-12-09

## Evidence boundary

The requested `EDXSO_SPEC.md` file is not present in this checkout, Git history, or the accessible attachment folders. This audit therefore uses the EDXSO assignment in the conversation as the available specification and marks any section-11 requirement that can only be proven from the missing file as blocked. No claim of full spec compliance is made until that file is supplied.

## Current implementation

- The six-stage phrase → post → commenter → analysis → ranking → results pipeline exists in `src/edxso_discovery/pipeline.py`.
- CSV/JSON imports are validated and normalized; LinkedIn URLs are never fetched or scraped.
- Semantic post scoring and eight-category profile classification use Sentence Transformers when enabled, with a clearly labeled deterministic fixture encoder for tests.
- Ranking is explainable and configurable; profile/post/relationship CSV and lossless JSON exports exist.
- Streamlit and CLI interfaces share the pipeline. The Streamlit app has synthetic-fixture and authorised-upload lanes.
- The bundled data is synthetic only: names start with `DEMO` and links use `example.com`.
- A public GitHub repository exists at `https://github.com/Avedeva/schoolsignal`.
- SQLite run storage records source provenance, selected posts, commenter relationships,
  profiles, evidence, and completeness; the UI and CLI can persist and delete local runs.
- CSV exports cover ranked profiles, posts, relationships, evidence, and completeness;
  JSON preserves all relationships and analysis records.
- Evaluation thresholds, ruff checks, pytest, compile checks, and a GitHub Actions workflow
  are present. Streamlit AppTest covers all dashboard screens with the synthetic fixture.

## Remaining gaps and explicit blockers

1. `EDXSO_SPEC.md` is missing, so exact section-11 compliance cannot be independently
   checked. Supply that file to complete the spec-specific audit.
2. No live LinkedIn post search or commenter API is connected. This is intentional: the
   assignment forbids unauthorised scraping and the repository has no provider credentials.
   A production source adapter remains a human/provider integration step.
3. A durable Streamlit Community Cloud URL requires a human GitHub/Streamlit account
   connection. This is not automated and must not trigger a payment or billing action.
4. Real Sentence Transformer weights may require network access on first run. Offline
   deterministic embeddings are clearly labeled and used for synthetic tests only.

## Verification evidence

The latest local gate is:

```text
ruff check .
All checks passed!

python -m pytest -q
42 passed
```

The suite includes SQLite round trips and cascade deletion, manual URL no-fetch
validation, commenter coverage/deduplication, evidence-aware ranking, evaluation
thresholds, CLI persistence/stateless modes, exports, and all Streamlit screens.

Additional final checks passed:

- `python -m compileall -q src tests app.py cli.py`
- `python cli.py --help`
- fixture CLI evaluation: post precision/recall 1.0, commenter coverage 1.0,
  ranking precision@3 1.0, explanation evidence coverage 1.0
- tracked-file secret scan: no key-like secrets found
- `git diff --check`
- fresh `streamlit run app.py --server.headless true --server.port 8502`
  reported local/network URLs; the temporary Cloudflare quick tunnel returned HTTP 200

## Safety invariants

- Never automate LinkedIn browsing, authentication, CAPTCHA handling, rate-limit bypass, or comment scraping.
- Never invent posts, commenters, profile URLs, employment history, or evidence.
- Keep synthetic records visibly synthetic and keep personal data out of fixtures, tests, and Git.
- A result must carry source provenance and a completeness status.
- Keep `data/*.sqlite3`, generated exports, provider credentials, and model caches out of Git.
