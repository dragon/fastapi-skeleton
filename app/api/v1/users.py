import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.api.dependencies import (
    CurrentUser,
    Pagination,
    SuperUser,
    UserServiceDep,
)
from app.schemas.user import UserCreate, UserList, UserRead, UserUpdate
from app.services.user_service import (
    InvalidCredentialsError,
    UserAlreadyExistsError,
    UserNotFoundError,
)

router = APIRouter(prefix="/users", tags=["users"])


# ---------------------------------------------------------------------------
# Collection endpoints
# ---------------------------------------------------------------------------


@router.get(
    "/",
    response_model=UserList,
    summary="List all users (superuser only)",
    description=(
        "Return a paginated list of all registered users. "
        "Requires superuser privileges. "
        "Use `page` and `page_size` query parameters to control pagination."
    ),
)
async def list_users(
    service: UserServiceDep,
    _current_user: SuperUser,
    pagination: Pagination,
) -> UserList:
    """Return a paginated list of users.

    Only superusers may access this endpoint.
    """
    return await service.list_users(
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.post(
    "/",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new user (superuser only)",
    description=(
        "Create a new user account directly (admin operation). "
        "For self-registration use **POST /auth/register** instead. "
        "Raises **409 Conflict** when the e-mail or username is already taken."
    ),
)
async def create_user(
    payload: UserCreate,
    service: UserServiceDep,
    _current_user: SuperUser,
) -> UserRead:
    """Create a new user account (admin only).

    Unlike the public ``/auth/register`` endpoint, this route allows a
    superuser to set ``is_active``, ``is_superuser``, etc. directly.
    """
    try:
        user = await service.create_user(payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


# ---------------------------------------------------------------------------
# "Me" endpoints – operate on the currently authenticated user
# ---------------------------------------------------------------------------


@router.get(
    "/me",
    response_model=UserRead,
    summary="Get the current user's profile",
    description="Return the profile of the currently authenticated user.",
)
async def get_me(current_user: CurrentUser) -> UserRead:
    """Return the authenticated user's own profile."""
    return UserRead.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserRead,
    summary="Update the current user's profile",
    description=(
        "Partially update the currently authenticated user's profile. "
        "Only the fields included in the request body will be changed. "
        "Users cannot promote themselves to superuser via this endpoint."
    ),
)
async def update_me(
    payload: UserUpdate,
    current_user: CurrentUser,
    service: UserServiceDep,
) -> UserRead:
    """Allow the authenticated user to update their own account.

    The ``is_superuser`` field is silently ignored to prevent
    privilege-escalation attacks; only superusers can change that flag
    via the admin ``PATCH /users/{user_id}`` endpoint.
    """
    # Prevent self-promotion to superuser: rebuild the payload from only the
    # fields the user explicitly set, but with is_superuser removed entirely
    # so it is never included in the UPDATE statement.
    safe_data = payload.model_dump(exclude_unset=True)
    safe_data.pop("is_superuser", None)
    safe_payload = UserUpdate.model_validate(safe_data)

    try:
        user = await service.update_user(current_user.id, safe_payload)
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate the current user's account",
    description=(
        "Soft-delete the currently authenticated user's account by setting "
        "``is_active=False``. The record is retained in the database. "
        "For a hard delete contact a superuser."
    ),
)
async def deactivate_me(
    current_user: CurrentUser,
    service: UserServiceDep,
) -> None:
    """Deactivate (soft-delete) the authenticated user's own account."""
    try:
        await service.deactivate_user(current_user.id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------------------------
# Single-resource endpoints (superuser or self)
# ---------------------------------------------------------------------------


UserIdPath = Annotated[
    uuid.UUID,
    Path(description="UUID of the target user."),
]


@router.get(
    "/{user_id}",
    response_model=UserRead,
    summary="Get a user by ID",
    description=(
        "Return the public profile of a user by their UUID. "
        "A regular user may only fetch their own profile; "
        "superusers may fetch any profile."
    ),
)
async def get_user(
    user_id: UserIdPath,
    current_user: CurrentUser,
    service: UserServiceDep,
) -> UserRead:
    """Fetch a single user profile.

    Non-superusers receive **403 Forbidden** when requesting another
    user's profile.
    """
    if not current_user.is_superuser and current_user.id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view this profile.",
        )

    try:
        user = await service.get_by_id(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


@router.patch(
    "/{user_id}",
    response_model=UserRead,
    summary="Update a user by ID (superuser only)",
    description=(
        "Partially update any user account, including privileged fields "
        "such as ``is_active`` and ``is_superuser``. "
        "Requires superuser privileges."
    ),
)
async def update_user(
    user_id: UserIdPath,
    payload: UserUpdate,
    service: UserServiceDep,
    _current_user: SuperUser,
) -> UserRead:
    """Admin endpoint: partially update any user account."""
    try:
        user = await service.update_user(user_id, payload)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except UserAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Hard-delete a user by ID (superuser only)",
    description=(
        "Permanently remove a user record from the database. "
        "This action is **irreversible**. "
        "Requires superuser privileges."
    ),
)
async def delete_user(
    user_id: UserIdPath,
    service: UserServiceDep,
    _current_user: SuperUser,
) -> None:
    """Admin endpoint: permanently delete a user account."""
    try:
        await service.delete_user(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "/{user_id}/verify",
    response_model=UserRead,
    summary="Mark a user's e-mail as verified (superuser only)",
    description=(
        "Set ``is_verified=True`` for the specified user. "
        "In a production system this would be triggered by an e-mail "
        "confirmation link rather than a direct admin call. "
        "Requires superuser privileges."
    ),
)
async def verify_user(
    user_id: UserIdPath,
    service: UserServiceDep,
    _current_user: SuperUser,
) -> UserRead:
    """Admin endpoint: mark a user's e-mail address as verified."""
    try:
        user = await service.verify_user(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)


@router.post(
    "/{user_id}/deactivate",
    response_model=UserRead,
    summary="Deactivate a user account (superuser only)",
    description=(
        "Set ``is_active=False`` for the specified user without deleting "
        "the record. The user will not be able to authenticate until "
        "reactivated. Requires superuser privileges."
    ),
)
async def deactivate_user(
    user_id: UserIdPath,
    service: UserServiceDep,
    _current_user: SuperUser,
) -> UserRead:
    """Admin endpoint: deactivate (soft-delete) a user account."""
    try:
        user = await service.deactivate_user(user_id)
    except UserNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return UserRead.model_validate(user)
