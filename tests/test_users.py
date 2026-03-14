import uuid
from typing import Any

import pytest
from httpx import AsyncClient

from app.models.user import User

# ---------------------------------------------------------------------------
# GET /api/v1/users/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_list_users_superuser(
    client: AsyncClient,
    superuser_auth_headers: dict,
    plain_user: User,
    superuser: User,
) -> None:
    """Superusers can retrieve a paginated list of all users."""
    response = await client.get("/api/v1/users/", headers=superuser_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "items" in data
    assert "page" in data
    assert "page_size" in data
    assert isinstance(data["items"], list)
    assert data["total"] >= 2  # plain_user + superuser at minimum


@pytest.mark.asyncio
async def test_list_users_forbidden_for_regular_user(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """Regular users receive 403 Forbidden when listing all users."""
    response = await client.get("/api/v1/users/", headers=user_auth_headers)

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_list_users_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated requests to list users return 401."""
    response = await client.get("/api/v1/users/")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_users_pagination_defaults(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Default pagination returns page=1 and page_size=20."""
    response = await client.get("/api/v1/users/", headers=superuser_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["page_size"] == 20


@pytest.mark.asyncio
async def test_list_users_custom_pagination(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Custom page and page_size parameters are honoured."""
    response = await client.get(
        "/api/v1/users/?page=1&page_size=5",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["page"] == 1
    assert data["page_size"] == 5
    assert len(data["items"]) <= 5


@pytest.mark.asyncio
async def test_list_users_page_size_exceeds_max_is_capped(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """A page_size > 100 should be rejected with 422."""
    response = await client.get(
        "/api/v1/users/?page_size=9999",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_list_users_invalid_page_returns_422(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """page=0 (below minimum) should return 422."""
    response = await client.get(
        "/api/v1/users/?page=0",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# POST /api/v1/users/
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_create_user_superuser(
    client: AsyncClient,
    superuser_auth_headers: dict,
    user_create_payload: dict,
) -> None:
    """Superusers can create new user accounts via the admin endpoint."""
    response = await client.post(
        "/api/v1/users/",
        json=user_create_payload,
        headers=superuser_auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == user_create_payload["email"]
    assert data["username"] == user_create_payload["username"]
    assert "id" in data
    assert "hashed_password" not in data
    assert "password" not in data


@pytest.mark.asyncio
async def test_create_user_forbidden_for_regular_user(
    client: AsyncClient,
    user_auth_headers: dict,
    user_create_payload: dict,
) -> None:
    """Regular users receive 403 when trying to create accounts via admin route."""
    response = await client.post(
        "/api/v1/users/",
        json=user_create_payload,
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_user_unauthenticated(
    client: AsyncClient,
    user_create_payload: dict,
) -> None:
    """Unauthenticated create-user requests return 401."""
    response = await client.post("/api/v1/users/", json=user_create_payload)

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_create_user_duplicate_email(
    client: AsyncClient,
    superuser_auth_headers: dict,
    plain_user: User,
    user_create_payload: dict,
) -> None:
    """Creating a user with an already-taken e-mail returns 409."""
    user_create_payload["email"] = plain_user.email
    user_create_payload["username"] = "brandnewusername"

    response = await client.post(
        "/api/v1/users/",
        json=user_create_payload,
        headers=superuser_auth_headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_create_user_duplicate_username(
    client: AsyncClient,
    superuser_auth_headers: dict,
    plain_user: User,
    user_create_payload: dict,
) -> None:
    """Creating a user with an already-taken username returns 409."""
    user_create_payload["email"] = "brandnew@example.com"
    user_create_payload["username"] = plain_user.username

    response = await client.post(
        "/api/v1/users/",
        json=user_create_payload,
        headers=superuser_auth_headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_create_user_invalid_payload(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Sending an empty payload to create-user returns 422."""
    response = await client.post(
        "/api/v1/users/",
        json={},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 422


# ---------------------------------------------------------------------------
# GET /api/v1/users/me
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_me_success(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """Authenticated user can retrieve their own profile."""
    response = await client.get("/api/v1/users/me", headers=user_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(plain_user.id)
    assert data["email"] == plain_user.email
    assert data["username"] == plain_user.username
    assert "hashed_password" not in data


@pytest.mark.asyncio
async def test_get_me_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated requests to /me return 401."""
    response = await client.get("/api/v1/users/me")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_me_superuser(
    client: AsyncClient,
    superuser: User,
    superuser_auth_headers: dict,
) -> None:
    """A superuser can also retrieve their own profile via /me."""
    response = await client.get("/api/v1/users/me", headers=superuser_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(superuser.id)
    assert data["is_superuser"] is True


@pytest.mark.asyncio
async def test_get_me_returns_correct_fields(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """The /me response includes all expected UserRead fields."""
    response = await client.get("/api/v1/users/me", headers=user_auth_headers)

    assert response.status_code == 200
    data = response.json()
    expected_fields = {
        "id",
        "email",
        "username",
        "full_name",
        "is_active",
        "is_superuser",
        "is_verified",
        "created_at",
        "updated_at",
    }
    assert expected_fields.issubset(data.keys())


# ---------------------------------------------------------------------------
# PATCH /api/v1/users/me
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_me_full_name(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """A user can update their own full_name."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"full_name": "Updated Name"},
        headers=user_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Name"


@pytest.mark.asyncio
async def test_update_me_email(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """A user can update their own e-mail address."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"email": "newemail@example.com"},
        headers=user_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["email"] == "newemail@example.com"


@pytest.mark.asyncio
async def test_update_me_username(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """A user can update their own username."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"username": "updatedusername"},
        headers=user_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["username"] == "updatedusername"


@pytest.mark.asyncio
async def test_update_me_cannot_self_promote_to_superuser(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """A regular user cannot elevate themselves to superuser."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"is_superuser": True},
        headers=user_auth_headers,
    )

    # Either the field is silently ignored (200) or forbidden (403);
    # it must NEVER result in is_superuser=True for a plain user.
    assert response.status_code in (200, 403)
    if response.status_code == 200:
        assert response.json()["is_superuser"] is False


@pytest.mark.asyncio
async def test_update_me_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated PATCH /me returns 401."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"full_name": "Ghost"},
    )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_update_me_invalid_email(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """Patching /me with an invalid e-mail returns 422."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"email": "not-valid-email"},
        headers=user_auth_headers,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_update_me_duplicate_email(
    client: AsyncClient,
    superuser: User,
    user_auth_headers: dict,
) -> None:
    """Patching /me with an e-mail already taken by another user returns 409."""
    response = await client.patch(
        "/api/v1/users/me",
        json={"email": superuser.email},
        headers=user_auth_headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_update_me_empty_body_is_noop(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """Sending an empty JSON object to PATCH /me changes nothing."""
    response = await client.patch(
        "/api/v1/users/me",
        json={},
        headers=user_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(plain_user.id)
    assert data["email"] == plain_user.email


# ---------------------------------------------------------------------------
# DELETE /api/v1/users/me
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_deactivate_me_success(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """A user can deactivate their own account; endpoint returns 204."""
    response = await client.delete("/api/v1/users/me", headers=user_auth_headers)

    assert response.status_code == 204
    assert response.content == b""


@pytest.mark.asyncio
async def test_deactivate_me_unauthenticated(client: AsyncClient) -> None:
    """Unauthenticated DELETE /me returns 401."""
    response = await client.delete("/api/v1/users/me")

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# GET /api/v1/users/{user_id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_get_user_by_id_own_profile(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """A user can fetch their own profile by ID."""
    response = await client.get(
        f"/api/v1/users/{plain_user.id}",
        headers=user_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(plain_user.id)


@pytest.mark.asyncio
async def test_get_user_by_id_other_user_forbidden(
    client: AsyncClient,
    superuser: User,
    user_auth_headers: dict,
) -> None:
    """A regular user cannot fetch another user's profile by ID."""
    response = await client.get(
        f"/api/v1/users/{superuser.id}",
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_get_user_by_id_superuser_can_fetch_any(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """A superuser can fetch any user's profile by ID."""
    response = await client.get(
        f"/api/v1/users/{plain_user.id}",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(plain_user.id)


@pytest.mark.asyncio
async def test_get_user_by_id_not_found(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Fetching a non-existent user ID returns 404."""
    non_existent_id = uuid.uuid4()
    response = await client.get(
        f"/api/v1/users/{non_existent_id}",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_user_by_id_invalid_uuid(
    client: AsyncClient,
    user_auth_headers: dict,
) -> None:
    """A malformed UUID in the path returns 422."""
    response = await client.get(
        "/api/v1/users/not-a-valid-uuid",
        headers=user_auth_headers,
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_get_user_by_id_unauthenticated(
    client: AsyncClient,
    plain_user: User,
) -> None:
    """Unauthenticated requests to GET /users/{id} return 401."""
    response = await client.get(f"/api/v1/users/{plain_user.id}")

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# PATCH /api/v1/users/{user_id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_update_user_by_id_superuser(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Superusers can update any user's profile fields."""
    response = await client.patch(
        f"/api/v1/users/{plain_user.id}",
        json={"full_name": "Admin Changed This"},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["full_name"] == "Admin Changed This"


@pytest.mark.asyncio
async def test_update_user_by_id_can_set_superuser_flag(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """A superuser can promote another user to superuser."""
    response = await client.patch(
        f"/api/v1/users/{plain_user.id}",
        json={"is_superuser": True},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["is_superuser"] is True


@pytest.mark.asyncio
async def test_update_user_by_id_can_deactivate(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """A superuser can deactivate a user by setting is_active=False."""
    response = await client.patch(
        f"/api/v1/users/{plain_user.id}",
        json={"is_active": False},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


@pytest.mark.asyncio
async def test_update_user_by_id_forbidden_for_regular_user(
    client: AsyncClient,
    superuser: User,
    user_auth_headers: dict,
) -> None:
    """Regular users cannot update other users' profiles via admin endpoint."""
    response = await client.patch(
        f"/api/v1/users/{superuser.id}",
        json={"full_name": "Hacked"},
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_update_user_by_id_not_found(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Updating a non-existent user returns 404."""
    response = await client.patch(
        f"/api/v1/users/{uuid.uuid4()}",
        json={"full_name": "Ghost"},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_update_user_by_id_conflict_email(
    client: AsyncClient,
    plain_user: User,
    superuser: User,
    superuser_auth_headers: dict,
) -> None:
    """Updating a user with an already-taken e-mail returns 409."""
    response = await client.patch(
        f"/api/v1/users/{plain_user.id}",
        json={"email": superuser.email},
        headers=superuser_auth_headers,
    )

    assert response.status_code == 409


@pytest.mark.asyncio
async def test_update_user_by_id_unauthenticated(
    client: AsyncClient,
    plain_user: User,
) -> None:
    """Unauthenticated PATCH /users/{id} returns 401."""
    response = await client.patch(
        f"/api/v1/users/{plain_user.id}",
        json={"full_name": "Ghost"},
    )

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# DELETE /api/v1/users/{user_id}
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_delete_user_superuser(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Superusers can permanently delete a user; endpoint returns 204."""
    user_id = plain_user.id

    response = await client.delete(
        f"/api/v1/users/{user_id}",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 204
    assert response.content == b""

    # Confirm the user is gone
    get_response = await client.get(
        f"/api/v1/users/{user_id}",
        headers=superuser_auth_headers,
    )
    assert get_response.status_code == 404


@pytest.mark.asyncio
async def test_delete_user_forbidden_for_regular_user(
    client: AsyncClient,
    superuser: User,
    user_auth_headers: dict,
) -> None:
    """Regular users cannot hard-delete other accounts."""
    response = await client.delete(
        f"/api/v1/users/{superuser.id}",
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_delete_user_not_found(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Deleting a non-existent user returns 404."""
    response = await client.delete(
        f"/api/v1/users/{uuid.uuid4()}",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_delete_user_unauthenticated(
    client: AsyncClient,
    plain_user: User,
) -> None:
    """Unauthenticated DELETE /users/{id} returns 401."""
    response = await client.delete(f"/api/v1/users/{plain_user.id}")

    assert response.status_code == 401


# ---------------------------------------------------------------------------
# POST /api/v1/users/{user_id}/verify
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_verify_user_superuser(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Superusers can mark a user's e-mail as verified."""
    # Ensure user starts unverified for this test
    response = await client.post(
        f"/api/v1/users/{plain_user.id}/verify",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["is_verified"] is True


@pytest.mark.asyncio
async def test_verify_user_forbidden_for_regular_user(
    client: AsyncClient,
    plain_user: User,
    user_auth_headers: dict,
) -> None:
    """Regular users cannot verify other users."""
    response = await client.post(
        f"/api/v1/users/{plain_user.id}/verify",
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_verify_user_not_found(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Verifying a non-existent user returns 404."""
    response = await client.post(
        f"/api/v1/users/{uuid.uuid4()}/verify",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_verify_user_unauthenticated(
    client: AsyncClient,
    plain_user: User,
) -> None:
    """Unauthenticated verify requests return 401."""
    response = await client.post(f"/api/v1/users/{plain_user.id}/verify")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_verify_already_verified_user_is_idempotent(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Verifying an already-verified user succeeds and remains verified."""
    # First verification
    await client.post(
        f"/api/v1/users/{plain_user.id}/verify",
        headers=superuser_auth_headers,
    )

    # Second verification should be idempotent
    response = await client.post(
        f"/api/v1/users/{plain_user.id}/verify",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["is_verified"] is True


# ---------------------------------------------------------------------------
# POST /api/v1/users/{user_id}/deactivate
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_deactivate_user_superuser(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Superusers can deactivate any user account."""
    response = await client.post(
        f"/api/v1/users/{plain_user.id}/deactivate",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["is_active"] is False
    assert data["id"] == str(plain_user.id)


@pytest.mark.asyncio
async def test_deactivate_user_forbidden_for_regular_user(
    client: AsyncClient,
    superuser: User,
    user_auth_headers: dict,
) -> None:
    """Regular users cannot deactivate other accounts via admin endpoint."""
    response = await client.post(
        f"/api/v1/users/{superuser.id}/deactivate",
        headers=user_auth_headers,
    )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_deactivate_user_not_found(
    client: AsyncClient,
    superuser_auth_headers: dict,
) -> None:
    """Deactivating a non-existent user returns 404."""
    response = await client.post(
        f"/api/v1/users/{uuid.uuid4()}/deactivate",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_deactivate_user_unauthenticated(
    client: AsyncClient,
    plain_user: User,
) -> None:
    """Unauthenticated deactivate requests return 401."""
    response = await client.post(f"/api/v1/users/{plain_user.id}/deactivate")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_deactivate_already_inactive_user_is_idempotent(
    client: AsyncClient,
    inactive_user: User,
    superuser_auth_headers: dict,
) -> None:
    """Deactivating an already-inactive user succeeds and stays deactivated."""
    response = await client.post(
        f"/api/v1/users/{inactive_user.id}/deactivate",
        headers=superuser_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["is_active"] is False


# ---------------------------------------------------------------------------
# Response shape – ensure sensitive fields are never exposed
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_user_response_never_exposes_password(
    client: AsyncClient,
    plain_user: User,
    superuser_auth_headers: dict,
) -> None:
    """No user endpoint should ever return hashed_password in the response."""
    endpoints = [
        ("GET", f"/api/v1/users/{plain_user.id}"),
        ("GET", "/api/v1/users/me"),
    ]

    for method, url in endpoints:
        if method == "GET":
            response = await client.get(url, headers=superuser_auth_headers)
        else:
            response = await client.request(method, url, headers=superuser_auth_headers)

        assert response.status_code == 200
        body = response.json()
        assert "hashed_password" not in body, (
            f"hashed_password was exposed in {method} {url}"
        )
        assert "password" not in body, f"password was exposed in {method} {url}"


# ---------------------------------------------------------------------------
# Health check (sanity)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient) -> None:
    """The /health endpoint is public and returns 200 with status=ok."""
    response = await client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "app" in data
    assert "version" in data
