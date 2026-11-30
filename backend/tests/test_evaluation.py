import pytest

from evaluation import evaluate_records


JOB_DESCRIPTION = (
    "Required: Python and REST APIs. Build reliable services and collaborate with teams."
)


def test_evaluation_reports_skill_metrics_and_rank_metrics_without_accuracy():
    dataset = [
        {
            "query_id": "backend-role",
            "resume_id": "python-engineer",
            "resume_text": "Skills\nPython\nREST APIs\nExperience\nBuilt Python REST APIs for backend services.",
            "job_description": JOB_DESCRIPTION,
            "relevant_skills": ["Python", "REST APIs"],
            "relevance_rating": 4,
        },
        {
            "query_id": "backend-role",
            "resume_id": "unrelated-profile",
            "resume_text": "Skills\nWatercolor\nProjects\nPainted landscapes and organized an art exhibit.",
            "job_description": JOB_DESCRIPTION,
            "relevant_skills": [],
            "relevance_rating": 0,
        },
    ]

    report = evaluate_records(dataset, dataset_sha256="repeatable-hash")

    assert report["records_evaluated"] == 2
    assert report["dataset_sha256"] == "repeatable-hash"
    assert report["skill_metrics"]["precision"] == 1
    assert report["skill_metrics"]["recall"] == 1
    assert report["skill_metrics"]["f1"] == 1
    assert report["ranking_metrics"]["mrr"] == 1
    assert report["ranking_metrics"]["ndcg"] == 1
    assert "accuracy" not in report


def test_evaluation_only_produces_ranking_metrics_for_labeled_query_groups():
    record = {
        "resume_id": "candidate",
        "resume_text": "Skills\nPython",
        "job_description": JOB_DESCRIPTION,
        "relevant_skills": ["Python"],
        "relevance_rating": 2,
        "query_id": "single-result-query",
    }

    report = evaluate_records([record])
    assert report["ranking_metrics"]["mrr"] is None
    assert report["ranking_metrics"]["ndcg"] is None
    assert report["ranking_metrics"]["query_groups_evaluated"] == 0


def test_evaluation_resolves_resume_ids_from_local_mapping():
    report = evaluate_records(
        [
            {
                "query_id": "role",
                "resume_id": "local-1",
                "job_description": JOB_DESCRIPTION,
                "relevant_skills": ["Python"],
                "relevance_rating": 1,
            }
        ],
        resume_texts={"local-1": "Skills\nPython"},
    )
    assert report["records_evaluated"] == 1
    with pytest.raises(ValueError, match="resume_id"):
        evaluate_records(
            [
                {
                    "query_id": "role",
                    "resume_id": "missing",
                    "job_description": JOB_DESCRIPTION,
                    "relevant_skills": [],
                }
            ]
        )


def test_evaluation_rejects_invalid_human_relevance_ratings():
    with pytest.raises(ValueError, match="0 to 4"):
        evaluate_records(
            [
                {
                    "resume_text": "Skills\nPython",
                    "job_description": JOB_DESCRIPTION,
                    "relevant_skills": [],
                    "relevance_rating": 8,
                    "query_id": "role",
                }
            ]
        )
