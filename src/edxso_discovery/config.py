"""Shared configuration for the discovery and ranking pipeline."""

DEFAULT_PHRASE = "K12 B2B Sales"
POST_LIMIT = 5
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

# The first three are the assignment's initial weights. Keep them in one place
# so later ranking changes remain visible and easy to explain.
SCORE_WEIGHTS = {
    "semantic_similarity": 0.50,
    "ecosystem_evidence": 0.30,
    "engagement_coverage": 0.20,
}

ENGAGEMENT_POSTS_FOR_FULL_COVERAGE = 3

TARGET_CATEGORIES = (
    (
        "school_consultant_or_advisor",
        "Education consultant or advisor who supports schools with strategy, operations, leadership, or procurement.",
    ),
    (
        "former_principal_or_school_leader",
        "Current or former school principal, headteacher, or senior school leader.",
    ),
    ("school_owner_or_director", "School owner, director, or education group leader."),
    ("school_trustee", "School trustee, board member, or governance professional."),
    (
        "education_entrepreneur",
        "Education entrepreneur building a school-focused education organisation.",
    ),
    (
        "edtech_founder_multiple_schools",
        "EdTech founder whose product or service works with multiple schools.",
    ),
    (
        "multi_school_advisor",
        "Professional who advises or supports multiple schools or institutions.",
    ),
    (
        "school_decision_maker_relationships",
        "Professional with relationships with school owners, principals, trustees, or directors.",
    ),
)
