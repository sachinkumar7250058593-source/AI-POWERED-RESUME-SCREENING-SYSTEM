import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from services.text_preprocessing import TFIDF_TOKEN_PATTERN, clean_text


class SemanticModelUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class SimilarityScores:
    score: int
    requested_mode: str
    used_mode: str
    tfidf: float
    semantic: float | None
    hybrid: float | None
    weights: dict[str, float]
    fallback_reason: str | None = None


@lru_cache(maxsize=1)
def _load_local_model(model_path: str):
    if not model_path.strip():
        raise SemanticModelUnavailable(
            "No local semantic model is configured. Install the optional model and set RESUMEAI_SEMANTIC_MODEL."
        )
    path = Path(model_path).expanduser().resolve()
    if not path.is_dir():
        raise SemanticModelUnavailable(
            "The configured semantic model directory does not exist. Set RESUMEAI_SEMANTIC_MODEL to a local model directory."
        )
    try:
        from sentence_transformers import SentenceTransformer
    except (ImportError, OSError, RuntimeError) as error:
        raise SemanticModelUnavailable(
            "Semantic matching is not installed. Install backend/requirements-semantic.txt."
        ) from error
    try:
        return SentenceTransformer(str(path), local_files_only=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise SemanticModelUnavailable(
            f"Could not load the local semantic model at {path}: {error}"
        ) from error


def _tfidf_similarity(resume_text: str, job_text: str) -> float:
    documents = [clean_text(resume_text), clean_text(job_text)]
    if not all(documents):
        return 0.0
    try:
        matrix = TfidfVectorizer(
            ngram_range=(1, 2),
            max_features=8_000,
            sublinear_tf=True,
            token_pattern=TFIDF_TOKEN_PATTERN,
        ).fit_transform(documents)
        similarity = float(cosine_similarity(matrix[0:1], matrix[1:2])[0, 0])
        return float(np.clip(similarity * 100, 0, 100))
    except ValueError:
        return 0.0


def _hybrid_weights() -> dict[str, float]:
    try:
        tfidf_weight = float(os.getenv("RESUMEAI_HYBRID_TFIDF_WEIGHT", "0.5"))
        semantic_weight = float(os.getenv("RESUMEAI_HYBRID_SEMANTIC_WEIGHT", "0.5"))
    except ValueError as error:
        raise ValueError("Hybrid matching weights must be numeric.") from error
    total = tfidf_weight + semantic_weight
    if (
        not np.isfinite(tfidf_weight)
        or not np.isfinite(semantic_weight)
        or not np.isfinite(total)
        or tfidf_weight < 0
        or semantic_weight < 0
        or total <= 0
    ):
        raise ValueError(
            "Hybrid matching weights must be finite, non-negative, and have a positive sum."
        )
    return {
        "tfidf": tfidf_weight / total,
        "semantic": semantic_weight / total,
    }


def calculate_similarity_scores(
    resume_text: str,
    job_text: str,
    mode: str | None = None,
) -> SimilarityScores:
    requested_mode = (mode or os.getenv("RESUMEAI_MATCH_MODE", "tfidf")).strip().lower()
    if requested_mode not in {"tfidf", "semantic", "hybrid"}:
        raise ValueError("Matching mode must be 'tfidf', 'semantic', or 'hybrid'.")

    tfidf_score = _tfidf_similarity(resume_text, job_text)
    empty_scores = SimilarityScores(
        score=round(tfidf_score),
        requested_mode=requested_mode,
        used_mode="tfidf",
        tfidf=round(tfidf_score, 2),
        semantic=None,
        hybrid=None,
        weights=_hybrid_weights(),
    )
    if requested_mode == "tfidf":
        return empty_scores

    try:
        model = _load_local_model(os.getenv("RESUMEAI_SEMANTIC_MODEL", ""))
        embeddings = np.asarray(
            model.encode([resume_text, job_text], normalize_embeddings=True)
        )
        if (
            embeddings.ndim != 2
            or embeddings.shape[0] != 2
            or embeddings.shape[1] == 0
            or not np.isfinite(embeddings).all()
        ):
            raise SemanticModelUnavailable(
                "The local semantic model returned an invalid embedding shape."
            )
        norms = np.linalg.norm(embeddings, axis=1)
        if np.any(norms == 0):
            raise SemanticModelUnavailable(
                "The local semantic model returned a zero-length embedding."
            )
        cosine = float(np.dot(embeddings[0], embeddings[1]) / (norms[0] * norms[1]))
        semantic_score = float(np.clip(cosine * 100, 0, 100))
    except SemanticModelUnavailable as error:
        return SimilarityScores(
            score=round(tfidf_score),
            requested_mode=requested_mode,
            used_mode="tfidf",
            tfidf=round(tfidf_score, 2),
            semantic=None,
            hybrid=None,
            weights=empty_scores.weights,
            fallback_reason=str(error),
        )
    except (OSError, RuntimeError, ValueError) as error:
        reason = f"Local semantic inference failed: {error}"
        return SimilarityScores(
            score=round(tfidf_score),
            requested_mode=requested_mode,
            used_mode="tfidf",
            tfidf=round(tfidf_score, 2),
            semantic=None,
            hybrid=None,
            weights=empty_scores.weights,
            fallback_reason=reason,
        )

    weights = empty_scores.weights
    hybrid_score = (
        weights["tfidf"] * tfidf_score + weights["semantic"] * semantic_score
    )
    used_score = tfidf_score if requested_mode == "tfidf" else semantic_score
    if requested_mode == "hybrid":
        used_score = hybrid_score
    return SimilarityScores(
        score=round(used_score),
        requested_mode=requested_mode,
        used_mode=requested_mode,
        tfidf=round(tfidf_score, 2),
        semantic=round(semantic_score, 2),
        hybrid=round(hybrid_score, 2),
        weights=weights,
    )


def calculate_similarity(
    resume_text: str,
    job_text: str,
    mode: str | None = None,
) -> int:
    return calculate_similarity_scores(resume_text, job_text, mode).score
