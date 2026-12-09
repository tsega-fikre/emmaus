import pytest
from httpx import AsyncClient
from app.core.config import settings
from app.core.security import create_access_token
import jwt


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert data["language"] == "am"


@pytest.mark.asyncio
async def test_admin_login_success(client: AsyncClient):
    response = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "SUPER_ADMIN" in data["roles"]
    assert data["email"] == settings.INITIAL_ADMIN_EMAIL


@pytest.mark.asyncio
async def test_admin_login_invalid_password(client: AsyncClient):
    response = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": "WrongPassword123!",
        },
    )
    assert response.status_code == 401
    assert "ስህተት" in response.json()["detail"]


@pytest.mark.asyncio
async def test_get_current_user_me(client: AsyncClient):
    # 1. Login
    login_res = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={
            "username": settings.INITIAL_ADMIN_EMAIL,
            "password": settings.INITIAL_ADMIN_PASSWORD,
        },
    )
    token = login_res.json()["access_token"]

    # 2. Call /me
    me_res = await client.get(
        f"{settings.API_V1_STR}/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    user_data = me_res.json()
    assert user_data["email"] == settings.INITIAL_ADMIN_EMAIL
    assert user_data["full_name"] == settings.INITIAL_ADMIN_FULL_NAME
    assert any(r["role_name"] == "SUPER_ADMIN" for r in user_data["roles"])


@pytest.mark.asyncio
async def test_both_login_endpoints_issue_versioned_tokens_and_auth_rejects_bad_versions(client: AsyncClient):
    form_login = await client.post(
        f"{settings.API_V1_STR}/auth/login",
        data={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    json_login = await client.post(
        f"{settings.API_V1_STR}/auth/login/json",
        json={"username": settings.INITIAL_ADMIN_EMAIL, "password": settings.INITIAL_ADMIN_PASSWORD},
    )
    assert form_login.status_code == 200
    assert json_login.status_code == 200

    payload = jwt.decode(
        json_login.json()["access_token"],
        settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
    )
    assert type(payload.get("ver")) is int
    user_id = payload["sub"]
    old_version_token = create_access_token(user_id, token_version=payload["ver"] - 1)
    missing_version_token = jwt.encode(
        {"sub": user_id, "exp": payload["exp"], "iat": payload["iat"]},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )

    for token in (old_version_token, missing_version_token):
        response = await client.get(
            f"{settings.API_V1_STR}/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 401

