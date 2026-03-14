from typing import Annotated

from fastapi import Depends, HTTPException, Query, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import decode_access_token
from app.models.user import User
from app.schemas.user import TokenPayload
from app.services.user_service import UserNotFoundError, UserService

# ---------------------------------------------------------------------------
# OAuth2 scheme – points to the login endpoint
# ---------------------------------------------------------------------------

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

# ---------------------------------------------------------------------------
# Database session dependency
# ---------------------------------------------------------------------------

DBSession = Annotated[AsyncSession, Depends(get_db)]

# ---------------------------------------------------------------------------
# Token / current-user dependencies
# ---------------------------------------------------------------------------


async def get_current_user(
    db: DBSession,
    token: Annotated[str, Depends(oauth2_scheme)],
) -> User:
    """Decode the JWT bearer token and return the matching User.

    Raises HTTP 401 when the token is missing, malformed, expired, or the
    referenced user no longer exists.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    token_data = TokenPayload(**payload)
    if token_data.sub is None:
        raise credentials_exception

    service = UserService(db)
    try:
        import uuid

        user = await service.get_by_id(uuid.UUID(token_data.sub))
    except (UserNotFoundError, ValueError):
        raise credentials_exception

    return user


async def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Return the current user only when their account is active.

    Raises HTTP 403 for deactivated accounts.
    """
    if not current_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Inactive user account.",
        )
    return current_user


async def get_current_superuser(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Return the current user only when they have superuser privileges.

    Raises HTTP 403 for non-superuser accounts.
    """
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superuser privileges required.",
        )
    return current_user


# ---------------------------------------------------------------------------
# Convenient type aliases for use in route signatures
# ---------------------------------------------------------------------------

CurrentUser = Annotated[User, Depends(get_current_active_user)]
SuperUser = Annotated[User, Depends(get_current_superuser)]

# ---------------------------------------------------------------------------
# Pagination dependency
# ---------------------------------------------------------------------------


class PaginationParams:
    """Reusable pagination query parameters.

    Usage::

        @router.get("/items")
        async def list_items(pagination: Annotated[PaginationParams, Depends()]):
            page      = pagination.page
            page_size = pagination.page_size
    """

    def __init__(
        self,
        page: int = Query(default=1, ge=1, description="Page number (1-based)."),
        page_size: int = Query(
            default=20, ge=1, le=100, description="Number of items per page (max 100)."
        ),
    ) -> None:
        self.page = page
        self.page_size = page_size

    @property
    def offset(self) -> int:
        """Calculate the SQL OFFSET value from the current page."""
        return (self.page - 1) * self.page_size


Pagination = Annotated[PaginationParams, Depends(PaginationParams)]

# ---------------------------------------------------------------------------
# User service dependency
# ---------------------------------------------------------------------------


def get_user_service(db: DBSession) -> UserService:
    """Provide a :class:`~app.services.user_service.UserService` instance.

    Usage::

        @router.get("/users/{user_id}")
        async def get_user(
            user_id: uuid.UUID,
            service: Annotated[UserService, Depends(get_user_service)],
        ):
            return await service.get_by_id(user_id)
    """
    return UserService(db)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]
