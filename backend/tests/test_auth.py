from datetime import timedelta

from fastapi.testclient import TestClient
import pymupdf
import pytest

import database
from auth import COOKIE_NAME, create_access_token
from main import app


@pytest.fixture(autouse=True)
def auth_configuration(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-signing-secret-that-is-long-enough")
    monkeypatch.setenv("JWT_EXPIRE_MINUTES", "30")
    monkeypatch.setenv("RESUMEAI_COOKIE_SECURE", "false")


def _client_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATA_DIR", tmp_path)
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "auth-test.sqlite3")


def _register(client, email="person@example.com", password="a-very-long-test-password"):
    return client.post(
        "/api/auth/register",
        json={"name": "Private Person", "email": email, "password": password},
    )


def test_registration_hashes_password_and_sets_http_only_cookie(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        response = _register(client)

        assert response.status_code == 201
        assert response.json()["name"] == "Private Person"
        assert response.json()["email"] == "person@example.com"
        assert "password" not in response.json()
        assert "password_hash" not in response.json()
        assert response.headers["set-cookie"].lower().find("httponly") >= 0
        assert "samesite=strict" in response.headers["set-cookie"].lower()
        assert response.json()["id"]
        stored = database.get_user_by_email("person@example.com")
        assert stored["password_hash"].startswith("$argon2id$")
        assert stored["password_hash"] != "a-very-long-test-password"
        assert client.get("/api/auth/me").json()["id"] == response.json()["id"]


def test_duplicate_email_invalid_credentials_and_registration_validation(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        assert _register(client).status_code == 201
        duplicate = _register(client, email="PERSON@example.com")
        assert duplicate.status_code == 409
        assert "already exists" in duplicate.json()["detail"]

        client.post("/api/auth/logout")
        invalid_password = client.post(
            "/api/auth/login",
            json={"email": "person@example.com", "password": "wrong-password"},
        )
        unknown_email = client.post(
            "/api/auth/login",
            json={"email": "unknown@example.com", "password": "wrong-password"},
        )
        assert invalid_password.status_code == unknown_email.status_code == 401
        assert invalid_password.json()["detail"] == unknown_email.json()["detail"]

        invalid_signup = client.post(
            "/api/auth/register",
            json={"name": "x", "email": "not-an-email", "password": "short"},
        )
        assert invalid_signup.status_code == 422


def test_user_apis_require_authentication(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        protected = [
            client.get("/api/auth/me"),
            client.get("/api/history"),
            client.get("/api/preferences"),
            client.get("/api/analyses/some-id"),
            client.get("/api/analyses/some-id/report"),
            client.delete("/api/history/some-id"),
            client.post("/api/resumes/parse", files={"resume": ("resume.pdf", b"x", "application/pdf")}),
            client.post(
                "/api/analyses",
                files={"resume": ("resume.pdf", b"x", "application/pdf")},
                data={"job_description": "A valid job description that is longer than fifty characters."},
            ),
        ]
    assert [response.status_code for response in protected] == [401] * len(protected)


def test_untrusted_browser_origin_cannot_mutate_auth_state(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        response = client.post(
            "/api/auth/register",
            headers={"Origin": "https://attacker.example"},
            json={
                "name": "Untrusted",
                "email": "cross-site@example.com",
                "password": "a-very-long-test-password",
            },
        )
    assert response.status_code == 403
    assert database.get_user_by_email("cross-site@example.com") is None


def test_expired_jwt_is_rejected(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        account = _register(client).json()
        token, _ = create_access_token(account["id"], timedelta(seconds=-1))
        client.cookies.clear()
        client.cookies.set(COOKIE_NAME, token, path="/api")
        response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert "expired" in response.json()["detail"].lower()


def test_history_reports_deletion_and_preferences_are_account_scoped(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        assert _register(client, "first@example.com").status_code == 201
        analysis_response = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", b"not a pdf", "application/pdf")},
            data={
                "job_title": "Backend role",
                "job_description": "A valid job description that is longer than fifty characters.",
            },
        )
        assert analysis_response.status_code == 400  # Invalid content must not create history.
        assert client.get("/api/history").json() == []

        assert client.put(
            "/api/preferences", json={"default_job_title": "Private role"}
        ).json()["default_job_title"] == "Private role"

        resume_pdf = pymupdf.open()
        page = resume_pdf.new_page()
        page.insert_text((72, 72), "First Candidate\nPython developer with REST API experience and SQL.")
        resume_content = resume_pdf.tobytes()
        resume_pdf.close()
        analysis_response = client.post(
            "/api/analyses",
            files={"resume": ("resume.pdf", resume_content, "application/pdf")},
            data={
                "job_title": "Backend role",
                "job_description": "Required: Python and REST APIs. SQL is preferred. Build stable local services.",
            },
        )
        assert analysis_response.status_code == 201
        analysis_id = analysis_response.json()["id"]
        original_cookie = client.cookies.get(COOKIE_NAME)
        assert client.get("/api/history").json()[0]["id"] == analysis_id

        assert client.post("/api/auth/logout").status_code == 204
        assert _register(client, "second@example.com").status_code == 201
        assert client.get("/api/history").json() == []
        assert client.get("/api/preferences").json()["default_job_title"] == ""
        assert client.get(f"/api/analyses/{analysis_id}").status_code == 404
        assert client.get(f"/api/analyses/{analysis_id}/report").status_code == 404
        assert client.delete(f"/api/history/{analysis_id}").status_code == 404

        client.post("/api/auth/logout")
        assert client.post(
            "/api/auth/login",
            json={"email": "first@example.com", "password": "a-very-long-test-password"},
        ).status_code == 200
        assert client.get(f"/api/analyses/{analysis_id}").status_code == 200
        assert client.get("/api/preferences").json()["default_job_title"] == "Private role"

        client.post("/api/auth/logout")
        client.cookies.set(COOKIE_NAME, original_cookie, path="/api")
        assert client.get("/api/auth/me").status_code == 401


def test_logout_clears_and_revokes_session_cookie(tmp_path, monkeypatch):
    _client_storage(tmp_path, monkeypatch)
    with TestClient(app) as client:
        assert _register(client).status_code == 201
        token = client.cookies.get(COOKIE_NAME)
        assert token
        logout = client.post("/api/auth/logout")
        assert logout.status_code == 204
        assert client.get("/api/auth/me").status_code == 401
        client.cookies.set(COOKIE_NAME, token, path="/api")
        assert client.get("/api/auth/me").status_code == 401
