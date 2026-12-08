"""Lazy Sentence Transformers analysis for professional context.

The analyzer compares supplied profile text with the eight configured school
ecosystem descriptions. It reports semantic evidence and keeps observed input
fields visible so inferred categories are not mistaken for facts.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from math import sqrt
from typing import Any

from .config import EMBEDDING_MODEL, TARGET_CATEGORIES
from .schemas import CategoryMatch, EvidenceRecord, ProfileAnalysis


class SentenceTransformerEncoder:
    """Load Sentence Transformers only when the first encode call is made."""

    def __init__(self, model_name: str = EMBEDDING_MODEL) -> None:
        self.model_name = model_name
        self._model: Any = None

    def encode(self, texts: Sequence[str]) -> Any:
        """Encode text with the configured model, downloading weights lazily."""

        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:  # pragma: no cover - environment dependent
                raise RuntimeError(
                    "sentence-transformers is required for live semantic analysis; "
                    "install requirements.txt first"
                ) from exc
            self._model = SentenceTransformer(self.model_name, device="cpu")
        return self._model.encode(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=False,
            show_progress_bar=False,
        )


class OfflineDemoEncoder:
    """Deterministic ten-dimensional encoder for fixtures and interface tests.

    shortcut: this is not a semantic model; use SentenceTransformerEncoder for
    real analysis.
    """

    _TERM_GROUPS = (
        ("consult", "advisor"),
        ("principal", "headteacher"),
        ("owner", "director"),
        ("trustee", "board member"),
        ("founder", "entrepreneur"),
        ("edtech", "education technology"),
        ("multiple schools", "school network"),
        ("multiple institutions", "multiple schools", "school network"),
        ("relationship", "decision maker", "decision-maker"),
        ("k12", "school"),
        ("b2b", "sales"),
    )

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        rows: list[list[float]] = []
        for text in texts:
            lowered = text.lower()
            rows.append(
                [
                    float(any(term in lowered for term in terms))
                    for terms in self._TERM_GROUPS
                ]
            )
        return rows


def _as_rows(encoded: Any, expected_rows: int) -> list[list[float]]:
    """Convert numpy-like or list-like encoder output into numeric rows."""

    if hasattr(encoded, "tolist"):
        encoded = encoded.tolist()
    if expected_rows == 1 and encoded and isinstance(encoded[0], (int, float)):
        encoded = [encoded]
    if not isinstance(encoded, Sequence) or len(encoded) != expected_rows:
        raise ValueError(
            f"Encoder returned {len(encoded) if hasattr(encoded, '__len__') else 'no'} "
            f"rows for {expected_rows} texts"
        )
    rows: list[list[float]] = []
    for row in encoded:
        if hasattr(row, "tolist"):
            row = row.tolist()
        if not isinstance(row, Sequence):
            raise ValueError("Encoder output rows must be numeric sequences")
        rows.append([float(value) for value in row])
    return rows


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Return cosine similarity, with zero for empty or zero-length vectors."""

    if len(left) != len(right):
        raise ValueError("Vectors must have the same dimensionality")
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def semantic_text_scores(
    query: str,
    texts: Sequence[str],
    encoder: Any,
) -> list[float]:
    """Batch-score text snippets against a query embedding on a 0–1 scale."""

    if not query.strip():
        raise ValueError("query cannot be blank")
    if not texts:
        return []
    rows = _as_rows(encoder.encode([query, *texts]), len(texts) + 1)
    query_vector = rows[0]
    return [
        max(0.0, min(1.0, cosine_similarity(query_vector, row)))
        for row in rows[1:]
    ]


def _bounded_score(cosine: float) -> float:
    """Map cosine similarity from [-1, 1] to an explainable 0–100 score."""

    return round(max(0.0, min(1.0, cosine)) * 100.0, 2)


_PROFILE_FIELDS = (
    ("current_role", "Current role"),
    ("organization", "Organization"),
    ("location", "Location"),
    ("headline", "Headline"),
    ("about", "About"),
    ("experience_summary", "Experience"),
)


def profile_evidence(profile: Mapping[str, Any]) -> list[str]:
    """Return the supplied professional fields used as semantic evidence."""

    evidence: list[str] = []
    for field, label in _PROFILE_FIELDS:
        value = str(profile.get(field, "") or "").strip()
        if value:
            evidence.append(f"{label}: {value}")
    return evidence


def profile_evidence_records(
    profile: Mapping[str, Any],
    *,
    profile_key: str,
    provenance: str = "source_observed",
    source_ref: str = "",
) -> list[EvidenceRecord]:
    """Create deterministic evidence IDs from supplied professional fields.

    ``verified`` remains false unless an upstream authorised source explicitly
    verifies a field; the model never upgrades an inference into a fact.
    """

    records: list[EvidenceRecord] = []
    for field, label in _PROFILE_FIELDS:
        value = str(profile.get(field, "") or "").strip()
        if not value:
            continue
        digest = sha256(
            f"{profile_key}|{field}|{value}|{provenance}|{source_ref}".encode("utf-8")
        ).hexdigest()[:16]
        records.append(
            {
                "evidence_id": f"ev-{digest}",
                "run_id": "",
                "profile_key": profile_key,
                "field_name": field,
                "value": value,
                "provenance": provenance,
                "verified": False,
                "source_ref": source_ref,
            }
        )
    return records


def build_profile_text(profile: Mapping[str, Any]) -> str:
    """Build the text sent to the embedding model from supplied fields only."""

    return " | ".join(profile_evidence(profile))


def _category_label(category_key: str) -> str:
    return category_key.replace("_", " ").capitalize()


class SemanticProfileAnalyzer:
    """Embed profiles and classify them against school-ecosystem prototypes."""

    def __init__(
        self,
        encoder: Any | None = None,
        *,
        threshold: float = 0.35,
        top_k: int = 3,
    ) -> None:
        if not -1.0 <= threshold <= 1.0:
            raise ValueError("threshold must be between -1 and 1")
        if top_k < 1:
            raise ValueError("top_k must be at least 1")
        self.encoder = encoder if encoder is not None else SentenceTransformerEncoder()
        self.threshold = threshold
        self.top_k = top_k

    def analyze(self, profiles: Sequence[Mapping[str, Any]]) -> list[ProfileAnalysis]:
        """Return one explainable semantic analysis for each supplied profile."""

        if not profiles:
            return []

        category_keys = [key for key, _ in TARGET_CATEGORIES]
        category_descriptions = [description for _, description in TARGET_CATEGORIES]
        category_vectors = _as_rows(
            self.encoder.encode(category_descriptions), len(category_descriptions)
        )
        profile_texts = [build_profile_text(profile) for profile in profiles]
        profile_vectors = _as_rows(
            self.encoder.encode(
                [text or "[no professional profile text]" for text in profile_texts]
            ),
            len(profile_texts),
        )

        results: list[ProfileAnalysis] = []
        for index, (profile, text, vector) in enumerate(
            zip(profiles, profile_texts, profile_vectors), start=1
        ):
            evidence = profile_evidence(profile)
            profile_key = str(profile.get("profile_url", "") or "") or (
                f"anonymous:{index}:{profile.get('name', '')}"
            )
            evidence_records = profile_evidence_records(
                profile,
                profile_key=profile_key,
            )
            if not evidence:
                results.append(
                    {
                        "name": str(profile.get("name", "") or ""),
                        "profile_url": str(profile.get("profile_url", "") or ""),
                        "profile_text": "",
                        "semantic_similarity": 0.0,
                        "strongest_categories": [],
                        "ecosystem_indicators": [],
                        "matches": [],
                        "evidence": [],
                        "evidence_records": [],
                        "explanation": "No professional profile information was supplied, so no category was inferred.",
                    }
                )
                continue

            ranked: list[tuple[str, float]] = []
            for category_key, category_vector in zip(category_keys, category_vectors):
                ranked.append((category_key, cosine_similarity(vector, category_vector)))
            ranked.sort(key=lambda item: item[1], reverse=True)
            top_matches = ranked[: self.top_k]
            matches: list[CategoryMatch] = []
            indicators: list[str] = []
            for category_key, similarity in ranked:
                matched = similarity >= self.threshold
                label = _category_label(category_key)
                if matched and (category_key, similarity) in top_matches:
                    indicators.append(label)
                matches.append(
                    {
                        "category_key": category_key,
                        "category_label": label,
                        "cosine_similarity": similarity,
                        "score": _bounded_score(similarity),
                        "matched": matched,
                        "evidence": evidence.copy(),
                    }
                )

            strongest = [category_key for category_key, _ in top_matches]
            best_score = _bounded_score(top_matches[0][1]) if top_matches else 0.0
            if indicators:
                explanation = (
                    f"Strongest semantic indicators: {', '.join(indicators)} "
                    f"(best score {best_score:.1f}/100). "
                    f"Observed evidence: {'; '.join(evidence)}"
                )
            else:
                explanation = (
                    f"No category crossed the semantic threshold of "
                    f"{_bounded_score(self.threshold):.1f}/100. "
                    f"Closest context: {_category_label(strongest[0]) if strongest else 'none'}. "
                    f"Observed evidence: {'; '.join(evidence)}"
                )
            results.append(
                {
                    "name": str(profile.get("name", "") or ""),
                    "profile_url": str(profile.get("profile_url", "") or ""),
                    "profile_text": text,
                    "semantic_similarity": best_score,
                    "strongest_categories": strongest,
                    "ecosystem_indicators": indicators,
                    "matches": matches,
                    "evidence": evidence,
                    "evidence_records": evidence_records,
                    "explanation": explanation,
                }
            )
        return results


def analyze_profiles(
    profiles: Sequence[Mapping[str, Any]],
    *,
    encoder: Any | None = None,
    threshold: float = 0.35,
    top_k: int = 3,
) -> list[ProfileAnalysis]:
    """Convenience entry point shared by future CLI and Streamlit callers."""

    return SemanticProfileAnalyzer(
        encoder=encoder,
        threshold=threshold,
        top_k=top_k,
    ).analyze(profiles)
