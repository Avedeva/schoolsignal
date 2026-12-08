# SchoolSignal milestone plan

This plan follows the requested build order. Each milestone is complete only after its code, tests, docs, and verification commands are updated. The missing `EDXSO_SPEC.md` is a standing blocker for exact section-11 sign-off; the assignment text remains the working behavioral specification.

## Verification contract

After every milestone:

```powershell
ruff check .
python -m pytest -q
```

If `ruff` is unavailable, install the pinned development dependency before continuing; do not silently skip the gate.

## Milestones

### 1. Data models, SQLite storage, test dataset — complete

- Add typed run/source/post/commenter/profile/evidence/completeness models.
- Add a small SQLite repository with schema versioning, run isolation, and delete-by-run controls.
- Move the synthetic fixture into a versioned test dataset with explicit provenance and no real personal data.
- Add repository tests for round trips, duplicate protection, and deletion.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 31 passed.

### 2. Post discovery and manual URL lane — complete

- Keep the import adapter as the default lawful path.
- Add manual post-URL submission that stores user-supplied URLs without fetching LinkedIn.
- Add source provenance, collection timestamp, and discovery status to each post.
- Keep semantic ranking over supplied snippets and make the five-post selection auditable.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 34 passed.

### 3. Commenter capture, de-duplication, completeness ledger — complete

- Persist supplied commenter/post relationships.
- Deduplicate only by normalized valid profile URL; never merge anonymous rows by name alone.
- Track expected relationship count, captured count, excluded rows, missing profile URLs, and coverage percentage.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 36 passed.

### 4. AI analysis with verified evidence, ranking — complete

- Store observed fields separately from model-inferred categories.
- Add evidence records with source field, text span/value, provenance, and verification state.
- Keep the existing semantic classifier and weighted score, but make every ranked explanation point to evidence IDs.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 37 passed.

### 5. Evaluation harness — complete

- Add fixture-level gold labels for post relevance and profile category relevance.
- Compute post precision/recall@5, commenter coverage, duplicate rate, ranking precision@k, and explanation evidence coverage.
- Add regression thresholds and a CLI evaluation command.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 39 passed; fixture evaluation passed all thresholds.

### 6. UI, CLI, exports, data controls — complete

- Connect Streamlit pages and CLI to persisted runs while preserving the shared pipeline.
- Add run/source status, completeness ledger, evidence drill-down, and delete/export controls.
- Export audit metadata, evidence, completeness, posts, profiles, and relationships as CSV/JSON.

Verification: `ruff check .` → All checks passed; `python -m pytest -q` → 42 passed. Streamlit AppTest exercised Overview, Discovery, Ranked Profiles, Profile Details, Post Traceability, Export, Data Controls, and Methodology without errors. CLI persistence and `--no-persist` were tested with a temporary SQLite database.

### 7. Tests, CI, docs, deployment readiness — complete with explicit blockers

- Add ruff configuration, CI workflow, full unit/integration/evaluation tests, and compile checks.
- Update README, technical note, demo script, and learn.md with the SQLite/data-control architecture.
- Verify every UI screen with Streamlit AppTest and launch smoke checks.
- Verify deployment packaging; permanent Streamlit Cloud connection remains a human account action and must not trigger payment.

Completed in this milestone: ruff configuration, GitHub Actions workflow, deployment instructions, CLI/Streamlit integration tests, and full export/data-control documentation. A fresh Streamlit process launched successfully on port 8502; the temporary public quick-tunnel endpoint returned HTTP 200. The permanent Streamlit Cloud account connection remains a human action.

Final verification evidence (2026-12-09):

```text
ruff check .                         → All checks passed!
python -m pytest -q                  → 42 passed in 4.02s
python -m compileall -q ...          → passed
python cli.py --help                 → usage printed
python cli.py --evaluate ...         → all fixture thresholds passed
secret scan                          → No key-like secrets found in tracked files.
git diff --check                     → passed
```

The exact `EDXSO_SPEC.md` was not supplied in the checkout, Git history, or
attachment folders, so section-11-specific sign-off is blocked until that file is
provided. The assignment text in the user request is implemented and audited in
`docs/AUDIT.md`.

## Decisions recorded

- SQLite is the local persistence boundary because it is built into Python, reviewable, and sufficient for the MVP.
- Manual URLs are stored as user-supplied references only; the application never dereferences them.
- Evidence quality is a separate completeness signal and does not silently alter the configured ranking weights.
- Synthetic data is retained for deterministic tests and demo only; no fabricated profile is presented as real.
