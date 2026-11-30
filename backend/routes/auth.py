from datetime import datetime, timezone
import logging
import os
import sqlite3
import uuid

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from auth import (
    COOKIE_NAME,
    TOKEN_ISSUER,
    create_access_token,
    get_signing_key,
    get_current_user,
    set_session_cookie,
)
from database import (
    create_user,
    get_user_by_email,
    revoke_token,
    verify_password,
)
from schemas import AuthUser, LoginCredentials, RegistrationPayload

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


def _issue_session(response: Response, user: dict) -> AuthUser:
    token, expires_at = create_access_token(user["id"])
    set_session_cookie(response, token, expires_at)
    return AuthUser.model_validate(user)


@router.post("/register", response_model=AuthUser, status_code=status.HTTP_201_CREATED)
def register(payload: RegistrationPayload, response: Response):
    user_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    try:
        user = create_user(
            user_id,
            payload.name.strip(),
            str(payload.email),
            payload.password,
            created_at,
        )
    except sqlite3.IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from error
    except (OSError, RuntimeError) as error:
        logger.exception("Could not create account.")
        raise HTTPException(status_code=500, detail="Could not create the account.") from error
    return _issue_session(response, user)


@router.post("/login", response_model=AuthUser)
def login(payload: LoginCredentials, response: Response):
    user = get_user_by_email(str(payload.email))
    password_matches = (
        verify_password(user["password_hash"], payload.password) if user else False
    )
    if not user or not password_matches:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _issue_session(response, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request, response: Response):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        try:
            claims = jwt.decode(
                token,
                get_signing_key(),
                algorithms=["HS256"],
                issuer=TOKEN_ISSUER,
                options={
                    "verify_exp": False,
                    "require": ["sub", "exp", "iat", "jti", "iss"],
                },
            )
            revoke_token(str(claims["jti"]), int(claims["exp"]))
        except (jwt.InvalidTokenError, KeyError, TypeError, ValueError, RuntimeError):
            pass
    response.delete_cookie(
        key=COOKIE_NAME,
        path="/api",
        secure=os.getenv("RESUMEAI_COOKIE_SECURE", "true").strip().lower() == "true",
        httponly=True,
        samesite="strict",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=AuthUser)
def current_user(user: dict = Depends(get_current_user)):
    return user
