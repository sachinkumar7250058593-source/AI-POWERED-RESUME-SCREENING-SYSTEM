import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

DATA_DIR = Path(os.getenv("RESUMEAI_DATA_DIR", Path(__file__).parent / "data")).resolve()
DATABASE_PATH = DATA_DIR / "resumeai.sqlite3"
password_hasher = PasswordHasher()


@contextmanager
def get_connection() -> Iterator[sqlite3.Connection]:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize_database() -> None:
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL COLLATE NOCASE UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS analyses (
                id TEXT PRIMARY KEY,
                candidate_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                match_score INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                result_json TEXT NOT NULL
            )
            """
        )
        analysis_columns = {
            row["name"] for row in connection.execute("PRAGMA table_info(analyses)")
        }
        if "owner_id" not in analysis_columns:
            connection.execute(
                "ALTER TABLE analyses ADD COLUMN owner_id TEXT REFERENCES users(id) ON DELETE CASCADE"
            )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS analyses_owner_created "
            "ON analyses(owner_id, created_at DESC)"
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS user_preferences (
                user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                default_job_title TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS revoked_tokens (
                jti TEXT PRIMARY KEY,
                expires_at INTEGER NOT NULL
            )
            """
        )
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS preferences (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                default_job_title TEXT NOT NULL DEFAULT ''
            )
            """
        )
        connection.execute(
            "INSERT OR IGNORE INTO preferences (id, default_job_title) VALUES (1, '')"
        )


def create_user(user_id: str, name: str, email: str, password: str, created_at: str) -> dict:
    password_hash = password_hasher.hash(password)
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO users (id, name, email, password_hash, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, name.strip(), email.strip().casefold(), password_hash, created_at),
        )
    return get_user_by_id(user_id)


def get_user_by_email(email: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (email.strip().casefold(),),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(user_id: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def revoke_token(jti: str, expires_at: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM revoked_tokens WHERE expires_at <= strftime('%s', 'now')")
        connection.execute(
            "INSERT OR IGNORE INTO revoked_tokens (jti, expires_at) VALUES (?, ?)",
            (jti, expires_at),
        )


def is_token_revoked(jti: str) -> bool:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT 1 FROM revoked_tokens WHERE jti = ? AND expires_at > strftime('%s', 'now')",
            (jti,),
        ).fetchone()
    return row is not None


def save_analysis(analysis_id: str, owner_id: str, candidate_name: str, job_title: str, match_score: int, created_at: str, result: dict) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO analyses "
            "(id, candidate_name, job_title, match_score, created_at, result_json, owner_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (analysis_id, candidate_name, job_title, match_score, created_at, json.dumps(result), owner_id),
        )


def list_analyses(owner_id: str) -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT id, candidate_name, job_title, match_score, created_at "
            "FROM analyses WHERE owner_id = ? ORDER BY created_at DESC",
            (owner_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_analysis(analysis_id: str, owner_id: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT result_json FROM analyses WHERE id = ? AND owner_id = ?",
            (analysis_id, owner_id),
        ).fetchone()
    if not row:
        return None

    result = json.loads(row["result_json"])
    job = result.setdefault("job", {})
    skills = result.setdefault("skills", {})
    job.setdefault("unspecified_skills", [])
    skills.setdefault("matched_unspecified", [])
    skills.setdefault("missing_unspecified", [])
    skills.setdefault("required_skill_count", len(job.get("required_skills", [])))
    scores = result.setdefault("similarity_scores", {})
    scores.setdefault("requested_mode", "legacy")
    scores.setdefault("used_mode", "legacy")
    scores.setdefault("tfidf", None)
    scores.setdefault("semantic", None)
    scores.setdefault("hybrid", None)
    scores.setdefault("hybrid_weights", None)
    scores.setdefault("fallback_reason", None)
    result.setdefault("extraction", {"method": "unknown", "ocr_pages": 0})
    result.setdefault("section_contributions", [])
    result.setdefault("section_contribution_explanation", "")
    keywords = result.setdefault("keywords", {})
    keywords.setdefault("matched_required", skills.get("matched_required", []))
    keywords.setdefault("missing_required", skills.get("missing_required", []))
    keywords.setdefault("missing_preferred", skills.get("missing_preferred", []))
    return result


def delete_analysis(analysis_id: str, owner_id: str) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM analyses WHERE id = ? AND owner_id = ?",
            (analysis_id, owner_id),
        )
    return cursor.rowcount > 0


def get_preferences(owner_id: str) -> dict:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT default_job_title FROM user_preferences WHERE user_id = ?",
            (owner_id,),
        ).fetchone()
    return {"default_job_title": row["default_job_title"] if row else ""}


def save_preferences(owner_id: str, default_job_title: str) -> dict:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO user_preferences (user_id, default_job_title) VALUES (?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET default_job_title = excluded.default_job_title",
            (owner_id, default_job_title.strip()),
        )
    return get_preferences(owner_id)
