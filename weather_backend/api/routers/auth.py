from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.ext.asyncio import AsyncSession

from weather_backend.api.schemas import GoogleLoginIn, PasswordLoginIn, TokenOut
from weather_backend.auth.service import (
    bearer_scheme,
    create_access_token,
    decode_bearer_credentials,
    ensure_token_not_revoked,
    token_expiration,
    token_subject,
    verify_google_id_token,
    verify_password_credentials,
)
from weather_backend.storage.database import get_session
from weather_backend.storage.models import RevokedToken

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/google", response_model=TokenOut)
async def login_with_google(payload: GoogleLoginIn) -> TokenOut:
    user_info = verify_google_id_token(payload.id_token)
    token, expires_in = create_access_token(
        subject=user_info["sub"], email=user_info.get("email")
    )
    return TokenOut(access_token=token, expires_in=expires_in)


@router.post("/password", response_model=TokenOut)
async def login_with_password(
    payload: PasswordLoginIn,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> TokenOut:
    user_info = await verify_password_credentials(session, payload.username, payload.password)
    token, expires_in = create_access_token(
        subject=user_info["sub"], email=user_info.get("email")
    )
    return TokenOut(access_token=token, expires_in=expires_in)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> None:
    payload = decode_bearer_credentials(credentials)
    await ensure_token_not_revoked(session, payload)
    session.add(
        RevokedToken(
            jti=payload["jti"],
            subject=token_subject(payload),
            expires_at=token_expiration(payload),
        )
    )
    await session.commit()
