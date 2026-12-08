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

## Gaps to close

1. No SQLite persistence or run-level audit ledger exists.
2. Post discovery is import-first only; the manual URL lane and provenance records need a first-class source adapter.
3. Commenter completeness is currently a warning/count, not a ledger of expected, captured, missing, and excluded relationships.
4. AI analysis exposes inferred categories but does not yet store verified evidence claims separately from model output.
5. There is no evaluation harness for ranking quality, coverage, or threshold regressions.
6. UI data controls need explicit retention/delete/export controls and run metadata.
7. CI, ruff configuration, and deployment smoke verification are not yet present.
8. The permanent Streamlit Cloud account connection is a human action; no payment or billing step is authorized.

## Safety invariants

- Never automate LinkedIn browsing, authentication, CAPTCHA handling, rate-limit bypass, or comment scraping.
- Never invent posts, commenters, profile URLs, employment history, or evidence.
- Keep synthetic records visibly synthetic and keep personal data out of fixtures, tests, and Git.
- A result must carry source provenance and a completeness status.
