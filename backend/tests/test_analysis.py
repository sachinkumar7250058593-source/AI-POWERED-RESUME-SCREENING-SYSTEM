from io import BytesIO
import os

from PIL import Image, ImageDraw, ImageFont
import pytest
import pymupdf
import pytesseract

from services.analysis_service import analyze_resume
from services.job_analyzer import analyze_job_description
from services.recommendation_engine import build_recommendations, extract_sections
from services.resume_parser import (
    ResumeParseError,
    extract_resume_document,
    extract_resume_text,
)
from services.report_generator import create_report
from services.skill_extractor import extract_skills
from services import similarity_engine
from services.similarity_engine import (
    SemanticModelUnavailable,
    calculate_similarity,
    calculate_similarity_scores,
)
from services.text_preprocessing import clean_text


def test_similarity_is_computed_and_bounded():
    resume = "Python developer using FastAPI and SQL"
    matched_score = calculate_similarity(resume, "Python developer needed with FastAPI and SQL")
    unrelated_score = calculate_similarity(resume, "Ceramic artist exploring watercolor and printmaking")
    assert 0 < matched_score <= 100
    assert matched_score > unrelated_score
    assert calculate_similarity("", "Python developer") == 0


def test_nltk_preprocessing_keeps_useful_technical_tokens_without_corpora():
    assert clean_text("Built a Node.js API. Visit https://example.com!") == "built a node.js api visit"


def test_analysis_reports_missing_skills_without_inventing_them():
    result = analyze_resume(
        "Jane Doe\njane@example.com\nSkills\nPython\nProjects\nBuilt a small Python app.",
        "We require Python and Docker. At least 3 years of experience.",
        "Backend Engineer",
    )
    assert result["candidate"]["name"] == "Jane Doe"
    assert result["candidate"]["email"] == "jane@example.com"
    assert "Docker" in result["skills"]["missing_required"]
    assert "Docker" not in result["candidate"]["technical_skills"]
    assert "not a guaranteed ATS score" in result["score_explanation"]


def test_job_skills_are_separated_by_context_and_word_boundaries():
    analysis = analyze_job_description(
        "Required: JavaScript and C++. React is nice to have."
    )
    assert analysis["required_skills"] == ["JavaScript", "C++"]
    assert analysis["preferred_skills"] == ["React"]
    assert "Java" not in analysis["required_skills"]


def test_job_skills_without_explicit_requirement_cues_remain_unclassified():
    analysis = analyze_job_description("The role uses Python and SQL to build reliable services.")
    assert analysis["required_skills"] == []
    assert analysis["preferred_skills"] == []
    assert analysis["unspecified_skills"] == ["Python", "SQL"]


def test_required_skill_coverage_is_not_reported_as_zero_when_no_requirements_exist():
    result = analyze_resume(
        "Jordan Example\nSkills\nPython and SQL",
        "The role uses Python and SQL to build reliable services.",
    )
    assert result["skills"]["required_skill_count"] == 0
    assert result["skills"]["required_coverage"] is None

    report = pymupdf.open(stream=create_report(result), filetype="pdf")
    report_text = "\n".join(page.get_text() for page in report)
    report.close()
    assert "Not calculated (no explicit required skills identified)" in report_text


def test_skill_synonyms_are_canonicalized_without_partial_word_matches():
    assert set(extract_skills("Used Amazon Web Services, K8s, Postgres and sklearn.")) == {
        "AWS",
        "Kubernetes",
        "PostgreSQL",
        "scikit-learn",
    }
    assert "Java" not in extract_skills("JavaScript developer")
    assert extract_skills("Natural Language Processing pipelines") == ["NLP"]
    classified = analyze_job_description(
        "Required: Amazon Web Services. K8s is nice to have."
    )
    assert classified["required_skills"] == ["AWS"]
    assert classified["preferred_skills"] == ["Kubernetes"]


def test_missing_sections_produce_grounded_suggestions_without_claims():
    resume = "Alex Candidate\nalex@example.com\nPython developer looking for an opportunity.\nSkills:"
    sections = extract_sections(resume)
    strengths, suggestions = build_recommendations(resume, sections, ["Docker"], ["observability"], ["Kubernetes"])
    combined = " ".join(
        [*strengths] + [item["title"] + item["why"] + item["action"] for item in suggestions]
    )
    assert not sections["projects"]
    assert not sections["education"]
    assert any("project" in item["title"].lower() for item in suggestions)
    assert any("education" in item["title"].lower() for item in suggestions)
    assert "if you genuinely have" in combined.lower()
    assert "preferred" in combined.lower()
    assert "observability" in combined
    assert "Docker" not in resume
    assert sections["skills"] == []


def test_project_metric_suggestions_are_conditional_and_use_verifiable_drafts():
    resume = "Built a small dashboard for class."
    sections = {"education": [], "skills": [], "projects": [resume], "experience": [], "certifications": []}
    _, suggestions = build_recommendations(resume, sections, [], [])
    metric_suggestion = next(item for item in suggestions if "outcomes" in item["title"].lower())
    assert "verify" in metric_suggestion["action"].lower()
    assert "Draft (verify" in next(item["draft"] for item in suggestions if item["draft"])


def test_weak_action_verbs_and_short_projects_get_resume_grounded_before_after_drafts():
    resume = "Experience\nResponsible for backend tasks.\nProjects\nBuilt app."
    sections = extract_sections(resume)
    _, suggestions = build_recommendations(resume, sections, [], [])
    action_suggestion = next(
        item for item in suggestions if item["title"] == "Lead with your specific contribution"
    )
    project_suggestion = next(
        item for item in suggestions if item["title"] == "Add useful detail to a project description"
    )
    assert action_suggestion["before"] == "Responsible for backend tasks."
    assert "draft—verify" in action_suggestion["draft"].lower()
    assert project_suggestion["before"] == "Built app."
    assert "[tools you used]" in project_suggestion["draft"]


def test_file_parser_rejects_mismatched_extensions():
    with pytest.raises(ResumeParseError, match="valid PDF"):
        extract_resume_text("resume.pdf", b"not a pdf document")


def test_file_parser_rejects_unsupported_and_empty_uploads():
    with pytest.raises(ResumeParseError, match="PDF or DOCX"):
        extract_resume_text("resume.txt", b"valid-looking text content that is long enough to parse")
    with pytest.raises(ResumeParseError, match="empty"):
        extract_resume_text("resume.docx", b"")


def test_pdf_resume_text_is_extracted():
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Jordan Example jordan@example.com Python developer with practical project experience.")
    content = document.tobytes()
    document.close()

    text = extract_resume_text("resume.pdf", content)
    assert "Jordan Example" in text
    assert "jordan@example.com" in text


def test_readable_pdf_skips_ocr(monkeypatch):
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Jordan Example jordan@example.com Python developer with practical project experience.")
    content = document.tobytes()
    document.close()
    monkeypatch.setattr(
        "services.resume_parser.pytesseract.image_to_string",
        lambda *args, **kwargs: pytest.fail("OCR should not run on a readable PDF"),
    )

    extracted = extract_resume_document("resume.pdf", content)
    assert extracted.method == "native_text"
    assert extracted.ocr_pages == 0


def _image_pdf() -> bytes:
    image = Image.new("RGB", (1700, 600), "white")
    drawing = ImageDraw.Draw(image)
    drawing.text(
        (60, 55),
        "Morgan Rivera | morgan@example.com\nPython developer with experience building reliable software projects.",
        fill="black",
        font=ImageFont.load_default(size=48),
        stroke_width=1,
    )
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG")
    document = pymupdf.open()
    page = document.new_page(width=612, height=216)
    page.insert_image(page.rect, stream=image_buffer.getvalue())
    content = document.tobytes()
    document.close()
    return content


def test_scanned_pdf_uses_ocr_and_reports_extraction_method(monkeypatch):
    monkeypatch.setattr(
        "services.resume_parser.pytesseract.image_to_string",
        lambda *args, **kwargs: "Morgan Rivera morgan@example.com Python developer with experience building reliable software projects.",
    )

    extracted = extract_resume_document("scanned.pdf", _image_pdf())
    assert extracted.method == "ocr"
    assert extracted.ocr_pages == 1
    assert "Morgan Rivera" in extracted.text


def test_image_only_pdf_is_read_by_real_tesseract_when_installed():
    if os.getenv("TESSERACT_CMD"):
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
    try:
        pytesseract.get_tesseract_version()
    except (pytesseract.TesseractNotFoundError, OSError):
        pytest.skip("Tesseract is not installed; install it to run the real OCR integration test.")

    extracted = extract_resume_document("scanned.pdf", _image_pdf())
    assert extracted.method == "ocr"
    assert extracted.ocr_pages == 1
    assert "Morgan" in extracted.text


def test_scanned_pdf_reports_missing_tesseract_clearly(monkeypatch):
    monkeypatch.setattr(
        "services.resume_parser.pytesseract.image_to_string",
        lambda *args, **kwargs: (_ for _ in ()).throw(pytesseract.TesseractNotFoundError()),
    )
    with pytest.raises(ResumeParseError, match="Tesseract was not found"):
        extract_resume_document("scanned.pdf", _image_pdf())


def test_ocr_rejects_excessive_page_counts_without_running_tesseract(monkeypatch):
    document = pymupdf.open()
    document.new_page()
    document.new_page()
    content = document.tobytes()
    document.close()
    monkeypatch.setattr("services.resume_parser.MAX_OCR_PAGES", 1)
    monkeypatch.setattr(
        "services.resume_parser.pytesseract.image_to_string",
        lambda *args, **kwargs: pytest.fail("OCR should not run past the page limit"),
    )
    with pytest.raises(ResumeParseError, match="at most 1 page"):
        extract_resume_document("scanned.pdf", content)


def test_unreadable_pdf_is_rejected():
    document = pymupdf.open()
    document.new_page()
    content = document.tobytes()
    document.close()
    with pytest.raises(ResumeParseError, match="enough readable text"):
        extract_resume_text("blank.pdf", content)


def test_semantic_mode_falls_back_to_tfidf_when_no_local_model_is_available(monkeypatch):
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", "")
    result = calculate_similarity_scores(
        "Python developer using FastAPI and SQL",
        "Python developer needed with FastAPI and SQL",
        mode="semantic",
    )
    assert result.requested_mode == "semantic"
    assert result.used_mode == "tfidf"
    assert result.semantic is None
    assert result.hybrid is None
    assert result.fallback_reason
    assert result.score == calculate_similarity(
        "Python developer using FastAPI and SQL",
        "Python developer needed with FastAPI and SQL",
        mode="tfidf",
    )


def test_semantic_model_loading_requires_a_local_model_directory(tmp_path, monkeypatch):
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", str(tmp_path / "missing-model"))
    try:
        similarity_engine._load_local_model(str(tmp_path / "missing-model"))
    except SemanticModelUnavailable as error:
        assert "does not exist" in str(error)
    else:
        raise AssertionError("A missing local model must be reported")


def test_invalid_hybrid_weights_are_rejected(monkeypatch):
    monkeypatch.setenv("RESUMEAI_HYBRID_TFIDF_WEIGHT", "0")
    monkeypatch.setenv("RESUMEAI_HYBRID_SEMANTIC_WEIGHT", "0")
    with pytest.raises(ValueError, match="positive sum"):
        calculate_similarity_scores("resume text", "job text", mode="hybrid")


def test_semantic_and_hybrid_scores_use_normalized_embedding_cosine(monkeypatch):
    class FakeSentenceModel:
        def encode(self, texts, normalize_embeddings):
            assert normalize_embeddings is True
            return [[1.0, 0.0], [0.6, 0.8]]

    monkeypatch.setattr(similarity_engine, "_load_local_model", lambda path: FakeSentenceModel())
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", "fake-local")
    semantic = calculate_similarity_scores("resume", "job", mode="semantic")
    assert semantic.semantic == 60.0
    assert semantic.used_mode == "semantic"
    assert semantic.score == 60
    assert semantic.hybrid is not None

    monkeypatch.setenv("RESUMEAI_HYBRID_TFIDF_WEIGHT", "1")
    monkeypatch.setenv("RESUMEAI_HYBRID_SEMANTIC_WEIGHT", "3")
    hybrid = calculate_similarity_scores("resume", "job", mode="hybrid")
    expected = (hybrid.tfidf * 0.25 + 60.0 * 0.75)
    assert hybrid.weights == {"tfidf": 0.25, "semantic": 0.75}
    assert hybrid.hybrid == round(expected, 2)
    assert hybrid.score == round(expected)


def test_configured_local_model_computes_real_semantic_and_hybrid_scores(monkeypatch):
    model_path = os.getenv("RESUMEAI_SEMANTIC_MODEL", "")
    if not model_path or not os.path.isdir(model_path):
        pytest.skip("Set RESUMEAI_SEMANTIC_MODEL to a local model for this integration test.")
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", model_path)
    similarity_engine._load_local_model.cache_clear()

    scores = calculate_similarity_scores(
        "Built Python backend APIs and reliable web services for customer-facing applications.",
        "Develop Python services and REST APIs that support reliable product experiences.",
        mode="hybrid",
    )
    assert scores.used_mode == "hybrid"
    assert scores.semantic is not None
    assert scores.hybrid is not None
    assert scores.fallback_reason is None
    assert 0 <= scores.score <= 100


def test_analysis_exposes_score_components_and_extraction_metadata(monkeypatch):
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", "")
    result = analyze_resume(
        "Jordan Example\nSkills\nPython\nProjects\nBuilt a Python API.",
        "Required: Python. Build backend services and work with product teams.",
        matching_mode="hybrid",
        extraction_method="ocr",
        ocr_pages=1,
    )
    assert result["similarity_scores"]["requested_mode"] == "hybrid"
    assert result["similarity_scores"]["used_mode"] == "tfidf"
    assert result["similarity_scores"]["fallback_reason"]
    assert result["extraction"] == {"method": "ocr", "ocr_pages": 1}
    assert result["section_contributions"]
