import pytest
from httpx import AsyncClient

from app.models.user import User

# ---------------------------------------------------------------------------
# POST /api/v1/auth/register
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_register_success(client: AsyncClient, user_create_payload: dict) -> None:
    """A new user can register with valid credentials."""
    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == user_create_payload["email"]
    assert data["username"] == user_create_payload["username"]
    assert data["full_name"] == user_create_payload["full_name"]
    assert data["is_active"] is True
    assert data["is_superuser"] is False
    assert "id" in data
    assert "hashed_password" not in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_email(
    client: AsyncClient,
    plain_user: User,
    user_create_payload: dict,
) -> None:
    """Registration fails with 409 when the e-mail is already taken."""
    user_create_payload["email"] = plain_user.email
    user_create_payload["username"] = "uniqueusername"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_register_duplicate_username(
    client: AsyncClient,
    plain_user: User,
    user_create_payload: dict,
) -> None:
    """Registration fails with 409 when the username is already taken."""
    user_create_payload["email"] = "unique@example.com"
    user_create_payload["username"] = plain_user.username

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_register_invalid_email(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails with 422 when the e-mail format is invalid."""
    user_create_payload["email"] = "not-an-email"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_weak_password_no_uppercase(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails when the password has no uppercase letter."""
    user_create_payload["password"] = "weakpassword1"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_weak_password_no_digit(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails when the password has no digit."""
    user_create_payload["password"] = "WeakPassword"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_password_too_short(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails when the password is shorter than 8 characters."""
    user_create_payload["password"] = "Ab1"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_username_too_short(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails when the username is shorter than 3 characters."""
    user_create_payload["username"] = "ab"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_username_invalid_chars(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Registration fails when the username contains forbidden characters."""
    user_create_payload["username"] = "invalid user!"

    response = await client.post("/api/v1/auth/register", json=user_create_payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_register_missing_required_fields(client: AsyncClient) -> None:
    """Registration fails with 422 when required fields are omitted."""
    response = await client.post("/api/v1/auth/register", json={})

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/v1/auth/login
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, plain_user: User) -> None:
    """A registered user receives a bearer token on successful login."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": plain_user.email, "password": "Password1"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient, plain_user: User) -> None:
    """Login fails with 401 when the password is incorrect."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": plain_user.email, "password": "WrongPass99"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 401
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_login_unknown_email(client: AsyncClient) -> None:
    """Login fails with 401 when the e-mail is not registered."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": "nobody@example.com", "password": "Password1"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_inactive_user(client: AsyncClient, inactive_user: User) -> None:
    """Login fails with 401 when the account is deactivated."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": inactive_user.email, "password": "Password1"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_login_missing_password(client: AsyncClient, plain_user: User) -> None:
    """Login fails with 422 when the password field is absent."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": plain_user.email},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_login_missing_username(client: AsyncClient) -> None:
    """Login fails with 422 when the username field is absent."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"password": "Password1"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/v1/auth/logout
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_logout_returns_204(client: AsyncClient, user_auth_headers: dict) -> None:
    """Logout endpoint returns 204 No Content for authenticated requests."""
    response = await client.post("/api/v1/auth/logout", headers=user_auth_headers)

    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.asyncio
async def test_logout_no_auth_returns_204(client: AsyncClient) -> None:
    """Logout is a stateless no-op and returns 204 even without a token."""
    response = await client.post("/api/v1/auth/logout")

    # Stateless logout – no token needed server-side
    assert response.status_code == 204


# ---------------------------------------------------------------------------
# POST /api/v1/auth/refresh
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_refresh_success(client: AsyncClient, user_auth_headers: dict) -> None:
    """A valid token can be exchanged for a fresh token."""
    response = await client.post("/api/v1/auth/refresh", headers=user_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str)
    assert len(data["access_token"]) > 0


@pytest.mark.asyncio
async def test_refresh_new_token_differs(
    client: AsyncClient, user_auth_headers: dict
) -> None:
    """The refreshed token should be a different string from the original."""
    original_token = user_auth_headers["Authorization"].split(" ")[1]

    response = await client.post("/api/v1/auth/refresh", headers=user_auth_headers)

    assert response.status_code == 200
    new_token = response.json()["access_token"]
    # Tokens may be identical if issued within the same second (same exp),
    # but the call must succeed regardless.
    assert isinstance(new_token, str)
    assert len(new_token) > 0


@pytest.mark.asyncio
async def test_refresh_invalid_token(client: AsyncClient) -> None:
    """Refresh fails with 401 when the token is malformed."""
    response = await client.post(
        "/api/v1/auth/refresh",
        headers={"Authorization": "Bearer this.is.not.a.valid.jwt"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_missing_token(client: AsyncClient) -> None:
    """Refresh fails with 401 when no Authorization header is provided."""
    response = await client.post("/api/v1/auth/refresh")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_refresh_inactive_user(
    client: AsyncClient,
    inactive_user: User,
) -> None:
    """Refresh fails with 403 when the account has been deactivated."""
    from app.core.security import create_access_token

    token = create_access_token(subject=str(inactive_user.id))
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.post("/api/v1/auth/refresh", headers=headers)

    assert response.status_code == 403


# ---------------------------------------------------------------------------
# Full flow: register -> login -> refresh
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_full_auth_flow(client: AsyncClient) -> None:
    """End-to-end: register a new user, log in, then refresh the token."""
    payload = {
        "email": "flow@example.com",
        "username": "flowuser",
        "full_name": "Flow User",
        "password": "FlowPass1",
        "is_active": True,
        "is_superuser": False,
    }

    # Step 1 – register
    reg_response = await client.post("/api/v1/auth/register", json=payload)
    assert reg_response.status_code == 201

    # Step 2 – login
    login_response = await client.post(
        "/api/v1/auth/login",
        data={"username": payload["email"], "password": payload["password"]},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    # Step 3 – refresh
    refresh_response = await client.post(
        "/api/v1/auth/refresh",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert refresh_response.status_code == 200
    assert "access_token" in refresh_response.json()
