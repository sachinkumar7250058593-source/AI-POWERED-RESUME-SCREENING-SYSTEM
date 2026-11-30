import re
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer

from services.job_analyzer import analyze_job_description
from services.recommendation_engine import build_recommendations, extract_sections
from services.similarity_engine import calculate_similarity_scores
from services.skill_extractor import extract_skills
from services.text_preprocessing import TFIDF_TOKEN_PATTERN, clean_text


def _candidate_details(text: str) -> dict:
    email = re.search(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b", text)
    phone = re.search(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)", text)
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    name = first_line if 1 <= len(first_line.split()) <= 5 and not re.search(r"@|https?://|\d{3}", first_line) else "Candidate"
    return {
        "name": name[:90],
        "email": email.group(0) if email else None,
        "phone": re.sub(r"\s+", " ", phone.group(0)).strip() if phone else None,
    }


def _keywords(resume_text: str, job_text: str) -> dict:
    documents = [clean_text(resume_text), clean_text(job_text)]
    try:
        vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),
            stop_words="english",
            max_features=5_000,
            token_pattern=TFIDF_TOKEN_PATTERN,
        )
        matrix = vectorizer.fit_transform(documents)
        terms = vectorizer.get_feature_names_out()
        job_weights = matrix[1].toarray().ravel()
        resume_terms = set(vectorizer.build_analyzer()(documents[0]))
        job_ranked = sorted(zip(terms, job_weights), key=lambda pair: pair[1], reverse=True)
        keywords = [{"term": term, "relevance": round(float(weight), 3), "found": term in resume_terms}
                    for term, weight in job_ranked if weight > 0.02 and len(term) > 2][:12]
        return {
            "important": keywords,
            "found": [item["term"] for item in keywords if item["found"]],
            "missing": [item["term"] for item in keywords if not item["found"]],
        }
    except ValueError:
        return {"important": [], "found": [], "missing": []}


def _section_contributions(sections: dict[str, list[str]], job_text: str) -> list[dict]:
    contributions = []
    for section, lines in sections.items():
        section_text = " ".join(lines).strip()
        if section_text:
            similarity = calculate_similarity_scores(section_text, job_text, "tfidf")
            contributions.append(
                {"section": section, "tfidf_similarity": round(similarity.tfidf)}
            )
    return sorted(
        contributions, key=lambda item: item["tfidf_similarity"], reverse=True
    )


def analyze_resume(
    resume_text: str,
    job_text: str,
    job_title: str | None = None,
    matching_mode: str = "tfidf",
    extraction_method: str = "native_text",
    ocr_pages: int = 0,
) -> dict:
    resume_skills = extract_skills(resume_text)
    job_analysis = analyze_job_description(job_text)
    required = job_analysis["required_skills"]
    preferred = job_analysis["preferred_skills"]
    unspecified = job_analysis["unspecified_skills"]
    matched_required = [skill for skill in required if skill in resume_skills]
    matched_preferred = [skill for skill in preferred if skill in resume_skills]
    matched_unspecified = [skill for skill in unspecified if skill in resume_skills]
    missing_required = [skill for skill in required if skill not in resume_skills]
    missing_preferred = [skill for skill in preferred if skill not in resume_skills]
    missing_unspecified = [skill for skill in unspecified if skill not in resume_skills]
    matched = list(dict.fromkeys(matched_required + matched_preferred + matched_unspecified))
    sections = extract_sections(resume_text)
    keyword_data = _keywords(resume_text, job_text)
    keyword_data.update(
        {
            "matched_required": matched_required,
            "missing_required": missing_required,
            "missing_preferred": missing_preferred,
        }
    )
    scores = calculate_similarity_scores(resume_text, job_text, matching_mode)
    score = scores.score

    section_scores = []
    if required:
        section_scores.append(
            {"section": "Required skills", "score": round(len(matched_required) / len(required) * 100)}
        )
    if preferred:
        section_scores.append(
            {"section": "Preferred skills", "score": round(len(matched_preferred) / len(preferred) * 100)}
        )
    if keyword_data["important"]:
        section_scores.append(
            {
                "section": "Keywords",
                "score": round(len(keyword_data["found"]) / len(keyword_data["important"]) * 100),
            }
        )
    section_scores.append(
        {
            "section": "Structure",
            "score": round(
                len([lines for lines in sections.values() if lines]) / len(sections) * 100
            ),
        }
    )
    strengths, improvements = build_recommendations(
        resume_text, sections, missing_required, keyword_data["missing"], missing_preferred,
    )

    # DataFrame keeps skill coverage calculations explicit and easy to extend.
    skill_frame = pd.DataFrame([
        {"skill": skill, "required": skill in required, "found": skill in resume_skills}
        for skill in list(dict.fromkeys(required + preferred))
    ])
    required_coverage = (
        round(float(skill_frame.loc[skill_frame["required"], "found"].mean() * 100))
        if not skill_frame.empty and skill_frame["required"].any()
        else None
    )

    method_names = {
        "tfidf": "TF-IDF cosine similarity",
        "semantic": "Local sentence-transformer cosine similarity",
        "hybrid": "Weighted TF-IDF and semantic cosine similarity",
    }
    matching_method = method_names[scores.used_mode]
    if scores.fallback_reason:
        matching_method += " (automatic TF-IDF fallback)"
    score_explanations = {
        "tfidf": (
            "The selected score is rounded TF-IDF cosine similarity × 100, based on weighted word and phrase overlap."
        ),
        "semantic": (
            "The selected score is rounded cosine similarity × 100 between locally generated sentence embeddings."
        ),
        "hybrid": (
            "The selected score is the configured weighted average of TF-IDF and semantic cosine scores."
        ),
    }
    score_explanation = (
        f"{score_explanations[scores.used_mode]} It is textual relevance only, not a guaranteed ATS score or a probability of getting hired."
    )
    if scores.fallback_reason:
        score_explanation += f" Semantic matching was unavailable, so this result uses TF-IDF only: {scores.fallback_reason}"

    return {
        "candidate": {**_candidate_details(resume_text), "education": sections["education"][:8],
                      "technical_skills": resume_skills, "projects": sections["projects"][:10],
                      "experience": sections["experience"][:10], "certifications": sections["certifications"][:8]},
        "job": {**job_analysis, "title": (job_title or "").strip()[:120] or "Untitled role"},
        "match_score": score,
        "score_explanation": score_explanation,
        "matching_method": matching_method,
        "similarity_scores": {
            "requested_mode": scores.requested_mode,
            "used_mode": scores.used_mode,
            "tfidf": scores.tfidf,
            "semantic": scores.semantic,
            "hybrid": scores.hybrid,
            "hybrid_weights": scores.weights,
            "fallback_reason": scores.fallback_reason,
            "formula": (
                "hybrid = (w_tfidf × tfidf + w_semantic × semantic) / "
                "(w_tfidf + w_semantic)"
            ),
        },
        "extraction": {"method": extraction_method, "ocr_pages": ocr_pages},
        "skills": {"matched": matched, "matched_required": matched_required, "matched_preferred": matched_preferred,
                   "matched_unspecified": matched_unspecified,
                   "missing_required": missing_required, "missing_preferred": missing_preferred,
                   "missing_unspecified": missing_unspecified,
                   "required_skill_count": len(required),
                   "additional": [skill for skill in resume_skills if skill not in required and skill not in preferred and skill not in unspecified],
                   "required_coverage": required_coverage},
        "breakdown": {name: {"present": bool(lines), "items": lines[:8]} for name, lines in sections.items()},
        "keywords": keyword_data,
        "strengths": strengths,
        "improvements": improvements,
        "section_scores": section_scores,
        "section_contributions": _section_contributions(sections, job_text),
        "section_contribution_explanation": (
            "Each present labeled resume section is compared independently to the job description using TF-IDF. These diagnostic comparisons are not additive and do not replace the selected overall matching score."
        ),
    }
