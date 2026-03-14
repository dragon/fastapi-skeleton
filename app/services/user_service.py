import uuid
from typing import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash, verify_password
from app.models.user import User
from app.schemas.user import UserCreate, UserList, UserRead, UserUpdate


class UserNotFoundError(Exception):
    """Raised when a requested user does not exist."""


class UserAlreadyExistsError(Exception):
    """Raised when email or username is already taken."""


class InvalidCredentialsError(Exception):
    """Raised when authentication credentials are invalid."""


class UserService:
    """Business-logic layer for User CRUD operations.

    All methods accept an :class:`AsyncSession` so the same service
    can be used both from FastAPI request handlers (via ``Depends``)
    and from background tasks / tests.

    Usage::

        service = UserService(db)
        user = await service.get_by_id(some_uuid)
    """

    def __init__(self, db: AsyncSession) -> None:
        self._db = db

    # ------------------------------------------------------------------
    # Read helpers
    # ------------------------------------------------------------------

    async def get_by_id(self, user_id: uuid.UUID) -> User:
        """Return a user by primary key.

        Raises :exc:`UserNotFoundError` when not found.
        """
        result = await self._db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            raise UserNotFoundError(f"User with id={user_id} not found.")
        return user

    async def get_by_email(self, email: str) -> User:
        """Return a user by e-mail address.

        Raises :exc:`UserNotFoundError` when not found.
        """
        result = await self._db.execute(
            select(User).where(User.email == email.lower().strip())
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise UserNotFoundError(f"User with email={email!r} not found.")
        return user

    async def get_by_username(self, username: str) -> User:
        """Return a user by username.

        Raises :exc:`UserNotFoundError` when not found.
        """
        result = await self._db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if user is None:
            raise UserNotFoundError(f"User with username={username!r} not found.")
        return user

    async def list_users(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
        active_only: bool = False,
    ) -> UserList:
        """Return a paginated list of users.

        Args:
            page: 1-based page number.
            page_size: Number of records per page (max 100).
            active_only: When True only active users are returned.

        Returns:
            :class:`~app.schemas.user.UserList` with pagination metadata.
        """
        page = max(1, page)
        page_size = min(max(1, page_size), 100)
        offset = (page - 1) * page_size

        query = select(User)
        count_query = select(func.count()).select_from(User)

        if active_only:
            query = query.where(User.is_active == True)  # noqa: E712
            count_query = count_query.where(User.is_active == True)  # noqa: E712

        total_result = await self._db.execute(count_query)
        total: int = total_result.scalar_one()

        result = await self._db.execute(
            query.order_by(User.created_at.desc()).offset(offset).limit(page_size)
        )
        users: Sequence[User] = result.scalars().all()

        return UserList(
            total=total,
            page=page,
            page_size=page_size,
            items=[UserRead.model_validate(u) for u in users],
        )

    # ------------------------------------------------------------------
    # Write helpers
    # ------------------------------------------------------------------

    async def create_user(self, data: UserCreate) -> User:
        """Register a new user.

        Raises :exc:`UserAlreadyExistsError` if email or username is taken.
        """
        await self._assert_email_free(data.email)
        await self._assert_username_free(data.username)

        user = User(
            email=data.email.lower().strip(),
            username=data.username,
            full_name=data.full_name,
            hashed_password=get_password_hash(data.password),
            is_active=data.is_active,
            is_superuser=data.is_superuser,
        )
        self._db.add(user)
        await self._db.flush()  # populate auto-generated fields (id, timestamps)
        await self._db.refresh(user)
        return user

    async def update_user(self, user_id: uuid.UUID, data: UserUpdate) -> User:
        """Partially update an existing user.

        Only fields that are explicitly set (not None) will be changed.
        Raises :exc:`UserNotFoundError` when the user does not exist.
        Raises :exc:`UserAlreadyExistsError` on duplicate email / username.
        """
        user = await self.get_by_id(user_id)

        update_data = data.model_dump(exclude_unset=True)

        if "email" in update_data:
            new_email: str = update_data["email"].lower().strip()
            if new_email != user.email:
                await self._assert_email_free(new_email)
            update_data["email"] = new_email

        if "username" in update_data:
            if update_data["username"] != user.username:
                await self._assert_username_free(update_data["username"])

        if "password" in update_data:
            update_data["hashed_password"] = get_password_hash(
                update_data.pop("password")
            )

        for field, value in update_data.items():
            setattr(user, field, value)

        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def delete_user(self, user_id: uuid.UUID) -> None:
        """Permanently delete a user.

        Raises :exc:`UserNotFoundError` when the user does not exist.
        """
        user = await self.get_by_id(user_id)
        await self._db.delete(user)
        await self._db.flush()

    async def deactivate_user(self, user_id: uuid.UUID) -> User:
        """Set ``is_active=False`` without deleting the record."""
        user = await self.get_by_id(user_id)
        user.is_active = False
        await self._db.flush()
        await self._db.refresh(user)
        return user

    async def verify_user(self, user_id: uuid.UUID) -> User:
        """Mark the user's e-mail address as verified."""
        user = await self.get_by_id(user_id)
        user.is_verified = True
        await self._db.flush()
        await self._db.refresh(user)
        return user

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------

    async def authenticate(self, email: str, password: str) -> User:
        """Validate credentials and return the matching :class:`User`.

        Raises :exc:`InvalidCredentialsError` when the email is unknown
        or the password does not match.
        """
        try:
            user = await self.get_by_email(email)
        except UserNotFoundError:
            # Use the same exception type to avoid user-enumeration attacks.
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(password, user.hashed_password):
            raise InvalidCredentialsError("Invalid email or password.")

        if not user.is_active:
            raise InvalidCredentialsError("User account is disabled.")

        return user

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _assert_email_free(self, email: str) -> None:
        result = await self._db.execute(
            select(User.id).where(User.email == email.lower().strip())
        )
        if result.scalar_one_or_none() is not None:
            raise UserAlreadyExistsError(f"Email {email!r} is already registered.")

    async def _assert_username_free(self, username: str) -> None:
        result = await self._db.execute(
            select(User.id).where(User.username == username)
        )
        if result.scalar_one_or_none() is not None:
            raise UserAlreadyExistsError(f"Username {username!r} is already taken.")
