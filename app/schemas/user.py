import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

# ---------------------------------------------------------------------------
# Token schemas
# ---------------------------------------------------------------------------


class Token(BaseModel):
    """Response schema returned after successful authentication."""

    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """Decoded JWT payload."""

    sub: str | None = None
    exp: int | None = None


# ---------------------------------------------------------------------------
# User – shared base
# ---------------------------------------------------------------------------


class UserBase(BaseModel):
    """Fields common to all User schemas."""

    email: EmailStr
    username: str = Field(..., min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$")
    full_name: str | None = Field(default=None, max_length=128)
    is_active: bool = True
    is_superuser: bool = False


# ---------------------------------------------------------------------------
# User – Create (registration)
# ---------------------------------------------------------------------------


class UserCreate(UserBase):
    """Schema used when registering a new user."""

    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter.")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit.")
        return v


# ---------------------------------------------------------------------------
# User – Update (partial edit)
# ---------------------------------------------------------------------------


class UserUpdate(BaseModel):
    """Schema used when updating an existing user (all fields optional)."""

    email: EmailStr | None = None
    username: str | None = Field(
        default=None, min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_-]+$"
    )
    full_name: str | None = Field(default=None, max_length=128)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None
    is_superuser: bool | None = None


# ---------------------------------------------------------------------------
# User – Read (public response)
# ---------------------------------------------------------------------------


class UserRead(UserBase):
    """Schema returned to API consumers – never exposes sensitive fields."""

    id: uuid.UUID
    is_verified: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# User – Login request
# ---------------------------------------------------------------------------


class UserLogin(BaseModel):
    """Credentials submitted to the /auth/login endpoint."""

    email: EmailStr
    password: str = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Paginated list helper
# ---------------------------------------------------------------------------


class UserList(BaseModel):
    """Paginated list of users."""

    total: int
    page: int
    page_size: int
    items: list[UserRead]
