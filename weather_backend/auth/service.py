from datetime import UTC, datetime, timedelta
import secrets
from time import perf_counter
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.config import AuthSettings
from weather_backend.api.request_timing import record_request_timing
from weather_backend.auth.password_hashing import verify_password
from weather_backend.storage.database import get_session
from weather_backend.storage.models import RevokedToken, User

bearer_scheme = HTTPBearer(auto_error=False)
auth_settings = AuthSettings()


def create_access_token(subject: str, email: str | None = None) -> tuple[str, int]:
    expires_delta = timedelta(minutes=auth_settings.jwt_expires_minutes)
    expires_at = datetime.now(tz=UTC) + expires_delta
    payload = {
        "sub": subject,
        "email": email,
        "iss": auth_settings.jwt_issuer,
        "aud": auth_settings.jwt_audience,
        "exp": expires_at,
        "iat": datetime.now(tz=UTC),
        "jti": secrets.token_hex(16),
    }
    token = jwt.encode(payload, auth_settings.jwt_secret, algorithm="HS256")
    return token, int(expires_delta.total_seconds())


def verify_google_id_token(token: str) -> dict:
    google_client_ids = auth_settings.google_client_id_list
    if not google_client_ids:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth is not configured",
        )

    request = google_requests.Request()
    last_error: Exception | None = None
    for audience in google_client_ids:
        try:
            user_info = google_id_token.verify_oauth2_token(token, request, audience=audience)
            verify_google_email_allowed(user_info.get("email"))
            return user_info
        except ValueError as exc:
            last_error = exc

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid Google ID token",
    ) from last_error


def verify_google_email_allowed(email: str | None) -> None:
    allowed_emails = auth_settings.google_allowed_email_list
    if not allowed_emails:
        return

    if email is None or email.lower() not in allowed_emails:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Google account is not allowed",
        )


async def verify_password_credentials(session: AsyncSession, username: str, password: str) -> dict:
    result = await session.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    if not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    return {"sub": f"password:{user.username}", "email": None}


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> dict:
    started_at = perf_counter()
    payload = decode_bearer_credentials(credentials)
    record_request_timing("jwt_decode", (perf_counter() - started_at) * 1000)
    started_at = perf_counter()
    await ensure_token_not_revoked(session, payload)
    record_request_timing("revocation_db", (perf_counter() - started_at) * 1000)
    return payload


def decode_bearer_credentials(credentials: HTTPAuthorizationCredentials | None) -> dict:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )

    try:
        return jwt.decode(
            credentials.credentials,
            auth_settings.jwt_secret,
            algorithms=["HS256"],
            audience=auth_settings.jwt_audience,
            issuer=auth_settings.jwt_issuer,
        )
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        ) from exc


async def ensure_token_not_revoked(session: AsyncSession, payload: dict) -> None:
    jti = payload.get("jti")
    if not isinstance(jti, str) or not jti:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )

    result = await session.execute(select(RevokedToken.id).where(RevokedToken.jti == jti))
    if result.scalar_one_or_none() is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Bearer token has been revoked",
        )


def token_expiration(payload: dict) -> datetime:
    exp = payload.get("exp")
    if not isinstance(exp, int):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )
    return datetime.fromtimestamp(exp, tz=UTC)


def token_subject(payload: dict) -> str:
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token",
        )
    return subject
