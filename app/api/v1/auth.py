from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import create_access_token
from app.schemas.user import Token, UserCreate, UserRead
from app.services.user_service import (
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserService,
)

router = APIRouter(prefix="/auth", tags=["auth"])

DBSession = Annotated[AsyncSession, Depends(get_db)]


@router.post(
    "/login",
    response_model=Token,
    summary="Obtain a JWT access token",
    description=(
        "Authenticate with **email** and **password** using the standard "
        "OAuth2 password flow. Returns a Bearer JWT token valid for "
        f"{settings.ACCESS_TOKEN_EXPIRE_MINUTES} minutes."
    ),
)
async def login(
    db: DBSession,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> Token:
    """Exchange credentials for a JWT access token.

    The ``username`` field of the OAuth2 form is treated as an e-mail address
    so that standard OAuth2 clients work without any extra configuration.
    """
    service = UserService(db)

    try:
        user = await service.authenticate(
            email=form_data.username,  # OAuth2 spec uses "username"
            password=form_data.password,
        )
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    access_token = create_access_token(
        subject=str(user.id),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return Token(access_token=access_token, token_type="bearer")


@router.post(
    "/register",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
    description=(
        "Create a new user account. "
        "The password must be at least 8 characters and contain "
        "at least one uppercase letter and one digit."
    ),
)
async def register(
    db: DBSession,
    payload: UserCreate,
) -> UserRead:
    """Register a new user.

    Returns the created user's public profile (no password hash exposed).
    Raises **409 Conflict** when the e-mail or username is already taken.
    """
    service = UserService(db)

    try:
        user = await service.create_user(payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Invalidate the current session (client-side)",
    description=(
        "Stateless logout — instructs the client to discard its token. "
        "No server-side token blacklist is maintained in this skeleton; "
        "add Redis-backed token revocation here if required."
    ),
)
async def logout() -> None:
    """Signal the client to drop the stored Bearer token.

    Because JWTs are stateless, actual revocation requires a server-side
    denylist (e.g. Redis).  This endpoint exists as a conventional hook
    for future implementation and for clients that expect a logout route.
    """
    return None


@router.post(
    "/refresh",
    response_model=Token,
    summary="Issue a new access token",
    description=(
        "Re-issue a fresh JWT for a still-valid token without requiring "
        "the user to re-enter their credentials. "
        "The original token must not be expired."
    ),
)
async def refresh_token(
    db: DBSession,
    token: Annotated[
        str,
        Depends(
            __import__(
                "fastapi.security", fromlist=["OAuth2PasswordBearer"]
            ).OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
        ),
    ],
) -> Token:
    """Issue a replacement access token for a still-valid JWT.

    Useful for sliding-session implementations where the frontend
    silently refreshes the token before expiry.
    """
    import uuid

    from app.api.dependencies import (
        get_current_active_user,  # local import avoids circular deps
    )
    from app.core.security import decode_access_token

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None or payload.get("sub") is None:
        raise credentials_exception

    try:
        user_id = uuid.UUID(payload["sub"])
    except ValueError:
        raise credentials_exception

    service = UserService(db)
    try:
        user = await service.get_by_id(user_id)
    except Exception:
        raise credentials_exception

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account.",
        )

    new_token = create_access_token(
        subject=str(user.id),
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )

    return Token(access_token=new_token, token_type="bearer")
