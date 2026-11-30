import math
from collections import defaultdict
from typing import Any

from services.analysis_service import analyze_resume


def _validate_record(
    record: dict[str, Any],
    index: int,
    resume_texts: dict[str, str],
) -> tuple[str, str]:
    if not isinstance(record, dict):
        raise ValueError(f"Dataset row {index} must be a JSON object.")
    resume_text = record.get("resume_text")
    if not resume_text and record.get("resume_id"):
        resume_text = resume_texts.get(str(record["resume_id"]))
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError(
            f"Dataset row {index} needs resume_text or a resume_id present in the resume-text mapping."
        )
    job_description = record.get("job_description")
    if not isinstance(job_description, str) or len(job_description.strip()) < 50:
        raise ValueError(
            f"Dataset row {index} needs a job_description with at least 50 characters."
        )
    relevant_skills = record.get("relevant_skills")
    if not isinstance(relevant_skills, list) or not all(
        isinstance(skill, str) for skill in relevant_skills
    ):
        raise ValueError(f"Dataset row {index} needs a relevant_skills string list.")
    rating = record.get("relevance_rating")
    if rating is not None and (
        isinstance(rating, bool)
        or not isinstance(rating, (int, float))
        or not math.isfinite(rating)
        or rating < 0
        or rating > 4
    ):
        raise ValueError(f"Dataset row {index} relevance_rating must be from 0 to 4.")
    if rating is not None and not record.get("query_id"):
        raise ValueError(
            f"Dataset row {index} needs query_id when relevance_rating is provided."
        )
    return resume_text, job_description


def _ranking_metrics(rows: list[dict[str, Any]]) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["relevance_rating"] is not None:
            grouped[row["query_id"]].append(row)

    reciprocal_ranks = []
    ndcgs = []
    for group in grouped.values():
        if len(group) < 2 or not any(row["relevance_rating"] > 0 for row in group):
            continue
        ranked = sorted(
            group, key=lambda row: (-row["predicted_score"], row["resume_id"])
        )
        first_relevant = next(
            (index for index, row in enumerate(ranked, start=1) if row["relevance_rating"] > 0),
            None,
        )
        if first_relevant is None:
            continue
        reciprocal_ranks.append(1 / first_relevant)

        def dcg(values: list[float]) -> float:
            return sum(
                (2**relevance - 1) / math.log2(rank + 1)
                for rank, relevance in enumerate(values, start=1)
            )

        actual = dcg([row["relevance_rating"] for row in ranked])
        ideal = dcg(
            sorted((row["relevance_rating"] for row in group), reverse=True)
        )
        if ideal:
            ndcgs.append(actual / ideal)

    if not reciprocal_ranks:
        return {
            "mrr": None,
            "ndcg": None,
            "query_groups_evaluated": 0,
            "note": "Provide at least two resumes per query_id with human relevance ratings and at least one relevant item.",
        }
    return {
        "mrr": round(sum(reciprocal_ranks) / len(reciprocal_ranks), 4),
        "ndcg": round(sum(ndcgs) / len(ndcgs), 4),
        "query_groups_evaluated": len(reciprocal_ranks),
        "note": "MRR treats ratings above 0 as relevant; NDCG uses graded 0–4 human ratings.",
    }


def evaluate_records(
    records: list[dict[str, Any]],
    resume_texts: dict[str, str] | None = None,
    dataset_sha256: str | None = None,
) -> dict[str, Any]:
    if not records:
        raise ValueError("The evaluation dataset has no records.")
    text_lookup = resume_texts or {}
    evaluated = []
    true_positive = false_positive = false_negative = 0

    for index, record in enumerate(records, start=1):
        resume_text, job_description = _validate_record(record, index, text_lookup)
        result = analyze_resume(
            resume_text,
            job_description,
            matching_mode="tfidf",
        )
        predicted = {skill.casefold() for skill in result["skills"]["matched"]}
        expected = {skill.casefold() for skill in record["relevant_skills"]}
        true_positive += len(predicted & expected)
        false_positive += len(predicted - expected)
        false_negative += len(expected - predicted)
        evaluated.append(
            {
                "query_id": str(record.get("query_id", "")),
                "resume_id": str(record.get("resume_id", f"row-{index}")),
                "relevance_rating": record.get("relevance_rating"),
                "predicted_score": result["match_score"],
            }
        )

    precision = true_positive / (true_positive + false_positive) if true_positive + false_positive else 0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0
    return {
        "evaluation_type": "manual-label evaluation; not a unit-test summary",
        "dataset_sha256": dataset_sha256,
        "records_evaluated": len(evaluated),
        "skill_metrics": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
            "true_positive": true_positive,
            "false_positive": false_positive,
            "false_negative": false_negative,
            "note": "Micro-averaged over cataloged resume skills matched to the job; labels must be manually verified.",
        },
        "ranking_metrics": _ranking_metrics(evaluated),
        "accuracy_note": "Accuracy is intentionally not reported; this module evaluates multilabel skill detection and relevance ranking, not a validated binary classification task.",
    }
