# Synthetic test dataset

`demo_posts.csv` and `demo_commenters.csv` are deterministic synthetic records for tests and demos only.

- Every name is prefixed with `DEMO`.
- Every URL uses `example.com`; none is a LinkedIn URL.
- No row represents a real person, post, employer, or comment.
- `source_type=synthetic_fixture` is the provenance marker.
- The expected demo shape is five posts, eleven supplied commenter relationships, and six deduplicated profile records.

Production runs must use an authorised export or compliant provider data and must retain its provenance instead of copying this fixture.
