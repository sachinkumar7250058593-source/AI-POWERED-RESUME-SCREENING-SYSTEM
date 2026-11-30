from datetime import datetime, timedelta, timezone
import os
import uuid

import jwt
from fastapi import HTTPException, Request, status

from database import get_user_by_id, is_token_revoked

COOKIE_NAME = "resumeai_session"
TOKEN_ISSUER = "resumeai"
DEFAULT_TOKEN_MINUTES = 30


def get_signing_key() -> str:
    secret = os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "JWT_SECRET_KEY must be configured with at least 32 bytes. "
            "Generate one with: python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
    return secret


def token_lifetime() -> timedelta:
    try:
        minutes = int(os.getenv("JWT_EXPIRE_MINUTES", str(DEFAULT_TOKEN_MINUTES)))
    except ValueError as error:
        raise RuntimeError("JWT_EXPIRE_MINUTES must be a positive integer.") from error
    if minutes < 1 or minutes > 24 * 60:
        raise RuntimeError("JWT_EXPIRE_MINUTES must be between 1 and 1440.")
    return timedelta(minutes=minutes)


def validate_auth_configuration() -> None:
    get_signing_key()
    token_lifetime()


def create_access_token(user_id: str, expires_delta: timedelta | None = None) -> tuple[str, int]:
    now = datetime.now(timezone.utc)
    expires_at = now + (expires_delta or token_lifetime())
    claims = {
        "sub": user_id,
        "iss": TOKEN_ISSUER,
        "iat": now,
        "exp": expires_at,
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(claims, get_signing_key(), algorithm="HS256"), int(expires_at.timestamp())


def set_session_cookie(response, token: str, expires_at: int) -> None:
    max_age = max(0, expires_at - int(datetime.now(timezone.utc).timestamp()))
    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        max_age=max_age,
        expires=datetime.fromtimestamp(expires_at, timezone.utc),
        path="/api",
        secure=os.getenv("RESUMEAI_COOKIE_SECURE", "true").strip().lower() == "true",
        httponly=True,
        samesite="strict",
    )


def get_current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in to access this resource.",
        )
    try:
        claims = jwt.decode(
            token,
            get_signing_key(),
            algorithms=["HS256"],
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "exp", "iat", "jti", "iss"]},
        )
    except jwt.InvalidTokenError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is invalid or has expired. Please sign in again.",
        ) from error

    user_id = claims.get("sub")
    token_id = claims.get("jti")
    if not isinstance(user_id, str) or not isinstance(token_id, str):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session is invalid. Please sign in again.",
        )
    if is_token_revoked(token_id):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has ended. Please sign in again.",
        )
    user = get_user_by_id(user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your account is unavailable. Please sign in again.",
        )
    return user
