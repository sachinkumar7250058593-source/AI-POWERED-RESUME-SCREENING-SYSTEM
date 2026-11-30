import copy
import io
import os
import sqlite3

from docx import Document
from fastapi.testclient import TestClient
import pymupdf
from PIL import Image, ImageDraw, ImageFont
import pytesseract
import pytest

import database
from main import app


@pytest.fixture(autouse=True)
def auth_configuration(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-signing-secret-that-is-long-enough")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("RESUMEAI_COOKIE_SECURE", "false")


def _register(client, email="owner@example.com", password="a-very-long-test-password"):
    response = client.post(
        "/api/auth/register",
        json={"name": "Test Owner", "email": email, "password": password},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _seed_legacy_database(database_path):
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE analyses (
                id TEXT PRIMARY KEY,
                candidate_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                match_score INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
            """
        )
        connection.execute(
            "INSERT INTO analyses VALUES (?, ?, ?, ?, ?, ?)",
            ("anonymous-legacy", "Legacy Candidate", "Legacy Role", 55,
             "2025-01-01T00:00:00+00:00", "{}"),
        )
        connection.execute(
            """
            CREATE TABLE preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                default_job_title TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            "INSERT INTO preferences VALUES (1, 'Legacy global preference')"
        )


def _resume_docx() -> bytes:
    document = Document()
    document.add_paragraph("Taylor Example")
    document.add_paragraph("taylor@example.com")
    document.add_heading("Skills", level=1)
    document.add_paragraph("Python, SQL, Git")
    document.add_heading("Projects", level=1)
    document.add_paragraph("Built a portfolio site using Python.")
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _resume_pdf() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Casey Example\ncasey@example.com\nPython developer with REST API experience and SQL.")
    content = document.tobytes()
    document.close()
    return content


def _scanned_resume_pdf() -> bytes:
    image = Image.new("RGB", (1700, 600), "white")
    ImageDraw.Draw(image).text(
        (60, 55),
        "Morgan Rivera | morgan@example.com\nPython developer with reliable software project experience.",
        fill="black",
        font=ImageFont.load_default(size=48),
        stroke_width=1,
    )
    image_buffer = io.BytesIO()
    image.save(image_buffer, format="PNG")
    document = pymupdf.open()
    page = document.new_page(width=612, height=216)
    page.insert_image(page.rect, stream=image_buffer.getvalue())
    content = document.tobytes()
    document.close()
    return content


def test_analysis_history_report_and_delete(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")
    _seed_legacy_database(database.DATABASE_PATH)

    with TestClient(app) as client:
        user = _register(client)
        assert client.get("/api/preferences").json()["default_job_title"] == ""
        preflight = client.options(
            "/api/preferences",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert preflight.status_code == 200
        assert "PUT" in preflight.headers["access-control-allow-methods"]
        assert preflight.headers["access-control-allow-credentials"] == "true"
        loopback_preflight = client.options(
            "/api/preferences",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "PUT",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        assert loopback_preflight.status_code == 200
        assert loopback_preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"

        preferences = client.put(
            "/api/preferences",
            json={"default_job_title": "Data Engineer"},
        )
        assert preferences.status_code == 200
        assert preferences.json()["default_job_title"] == "Data Engineer"
        assert client.get("/api/preferences").json()["default_job_title"] == "Data Engineer"
        assert client.put(
            "/api/preferences",
            json={"default_job_title": "x" * 121},
        ).status_code == 422

        response = client.post(
            "/api/analyses",
            files={"resume": ("resume.docx", _resume_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
            data={"job_title": "Python Engineer", "job_description": "We require Python and SQL. Experience with Docker is a plus. Build REST APIs with Git."},
        )
        assert response.status_code == 201
        analysis = response.json()
        assert analysis["candidate"]["name"] == "Taylor Example"
        assert "Docker" in analysis["skills"]["missing_preferred"]
        assert analysis["similarity_scores"]["used_mode"] == "tfidf"
        assert analysis["extraction"]["method"] == "native_text"

        history = client.get("/api/history")
        assert history.status_code == 200
        assert len(history.json()) == 1
        assert history.json()[0]["id"] == analysis["id"]

        report = client.get(f"/api/analyses/{analysis['id']}/report")
        assert report.status_code == 200
        assert report.headers["content-type"] == "application/pdf"
        assert report.content.startswith(b"%PDF-")
        generated_report = pymupdf.open(stream=report.content, filetype="pdf")
        report_text = "\n".join(page.get_text() for page in generated_report)
        generated_report.close()
        assert "Taylor Example" in report_text
        assert "Docker" in report_text
        assert "Missing preferred skills (optional)" in report_text
        assert "TF-IDF:" in report_text
        assert "Required skill coverage:" in report_text

        assert client.delete(f"/api/history/{analysis['id']}").status_code == 204
        assert client.get(f"/api/analyses/{analysis['id']}").status_code == 404
        assert client.get("/api/history").json() == []
        assert client.get("/api/analyses/anonymous-legacy").status_code == 404
        assert client.get("/api/analyses/anonymous-legacy/report").status_code == 404
        assert client.delete("/api/history/anonymous-legacy").status_code == 404
        assert client.get("/api/preferences").json()["default_job_title"] == "Data Engineer"
        with sqlite3.connect(database.DATABASE_PATH) as connection:
            row = connection.execute(
                "SELECT owner_id FROM analyses WHERE id = 'anonymous-legacy'"
            ).fetchone()
        assert row == (None,)

        legacy = copy.deepcopy(analysis)
        legacy["id"] = "legacy-analysis"
        legacy["job"].pop("unspecified_skills")
        legacy["skills"].pop("matched_unspecified")
        legacy["skills"].pop("missing_unspecified")
        legacy["skills"].pop("required_skill_count")
        legacy.pop("similarity_scores")
        legacy.pop("extraction")
        legacy.pop("section_contributions")
        legacy.pop("section_contribution_explanation")
        database.save_analysis(
            legacy["id"],
            user["id"],
            legacy["candidate"]["name"],
            legacy["job"]["title"],
            legacy["match_score"],
            legacy["created_at"],
            legacy,
        )
        restored = client.get(f"/api/analyses/{legacy['id']}")
        assert restored.status_code == 200
        assert restored.json()["job"]["unspecified_skills"] == []
        assert restored.json()["skills"]["matched_unspecified"] == []
        assert restored.json()["skills"]["missing_unspecified"] == []
        assert restored.json()["skills"]["required_skill_count"] == len(analysis["job"]["required_skills"])
        assert restored.json()["similarity_scores"]["tfidf"] is None
        assert restored.json()["extraction"]["method"] == "unknown"
        assert client.delete(f"/api/history/{legacy['id']}").status_code == 204


def test_semantic_request_falls_back_to_real_tfidf_score(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", "")
    with TestClient(app) as client:
        _register(client)
        response = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", _resume_pdf(), "application/pdf")},
            data={
                "matching_mode": "semantic",
                "job_title": "Backend Developer",
                "job_description": "Required: Python and REST APIs. SQL is preferred. Build stable local services.",
            },
        )
    assert response.status_code == 201
    result = response.json()
    assert result["similarity_scores"]["requested_mode"] == "semantic"
    assert result["similarity_scores"]["used_mode"] == "tfidf"
    assert result["similarity_scores"]["fallback_reason"]
    assert result["match_score"] == round(result["similarity_scores"]["tfidf"])
    assert "automatic TF-IDF fallback" in result["matching_method"]


def test_hybrid_api_and_report_use_a_configured_local_model(tmp_path, monkeypatch):
    model_path = os.getenv("RESUMEAI_SEMANTIC_MODEL", "")
    if not model_path or not os.path.isdir(model_path):
        pytest.skip("Set RESUMEAI_SEMANTIC_MODEL to a local model for this integration test.")
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")
    monkeypatch.setenv("RESUMEAI_SEMANTIC_MODEL", model_path)

    with TestClient(app) as client:
        _register(client)
        response = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", _resume_pdf(), "application/pdf")},
            data={
                "matching_mode": "hybrid",
                "job_title": "Backend Developer",
                "job_description": "Required: Python and REST APIs. SQL is preferred. Build stable local services.",
            },
        )
        assert response.status_code == 201
        result = response.json()
        assert result["similarity_scores"]["used_mode"] == "hybrid"
        assert result["similarity_scores"]["semantic"] is not None
        assert result["similarity_scores"]["hybrid"] is not None
        assert result["similarity_scores"]["fallback_reason"] is None

        report = client.get(f"/api/analyses/{result['id']}/report")
        assert report.status_code == 200
        assert report.content.startswith(b"%PDF-")
        pdf = pymupdf.open(stream=report.content, filetype="pdf")
        report_text = "\n".join(page.get_text() for page in pdf)
        pdf.close()
        assert "Semantic:" in report_text
        assert "Hybrid:" in report_text


def test_upload_rejects_files_over_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")
    with TestClient(app) as client:
        _register(client)
        response = client.post(
            "/api/resumes/parse",
            files={"resume": ("too-large.pdf", b"x" * (5 * 1024 * 1024 + 1), "application/pdf")},
        )
    assert response.status_code == 413


def test_scanned_pdf_upload_returns_ocr_metadata(tmp_path, monkeypatch):
    if os.getenv("TESSERACT_CMD"):
        pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]
    try:
        pytesseract.get_tesseract_version()
    except (pytesseract.TesseractNotFoundError, OSError):
        pytest.skip("Install Tesseract OCR to run the scanned-PDF API integration test.")
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")

    with TestClient(app) as client:
        _register(client)
        response = client.post(
            "/api/resumes/parse",
            files={"resume": ("scanned-resume.pdf", _scanned_resume_pdf(), "application/pdf")},
        )

    assert response.status_code == 200
    result = response.json()
    assert result["extraction_method"] == "ocr"
    assert result["ocr_pages"] == 1
    assert result["characters_extracted"] >= 40


def test_pdf_analysis_and_invalid_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.sqlite3")
    blank_pdf = pymupdf.open()
    blank_pdf.new_page()
    unreadable_pdf = blank_pdf.tobytes()
    blank_pdf.close()
    with TestClient(app) as client:
        _register(client)
        empty_job = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", _resume_pdf(), "application/pdf")},
            data={"job_description": ""},
        )
        assert empty_job.status_code == 422

        invalid_file = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", b"not pdf content", "application/pdf")},
            data={"job_description": "A valid job description of more than fifty characters."},
        )
        assert invalid_file.status_code == 400

        unreadable = client.post(
            "/api/analyses",
            files={"resume": ("blank.pdf", unreadable_pdf, "application/pdf")},
            data={"job_description": "A valid job description of more than fifty characters."},
        )
        assert unreadable.status_code == 400
        assert "readable text" in unreadable.json()["detail"]

        response = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", _resume_pdf(), "application/pdf")},
            data={"job_title": "Backend Developer", "job_description": "Required: Python and REST APIs. SQL is preferred. Build stable local services."},
        )
        assert response.status_code == 201
        analysis = response.json()
        assert analysis["match_score"] > 0
        assert "Python" in analysis["skills"]["matched_required"]
        assert "SQL" in analysis["skills"]["matched_preferred"]
        assert "Docker" not in analysis["skills"]["missing_required"]
        assert any("project" in item["title"].lower() for item in analysis["improvements"])
        assert all("achieved" not in item["action"].lower() for item in analysis["improvements"])
        assert client.get("/api/history").json()[0]["id"] == analysis["id"]
        report = client.get(f"/api/analyses/{analysis['id']}/report")
        assert report.status_code == 200 and report.content.startswith(b"%PDF-")
        assert client.delete(f"/api/history/{analysis['id']}").status_code == 204
        assert client.get("/api/history").json() == []
