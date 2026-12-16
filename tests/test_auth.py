import pytest
from httpx import AsyncClient

from tests.conftest import register_and_login


@pytest.mark.asyncio
async def test_register_user(client: AsyncClient):
    payload = {
        "first_name": "Ivan",
        "last_name": "Petrov",
        "login": "ivan",
        "password": "secret123",
    }
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201
    data = resp.json()
    assert data["login"] == "ivan"
    assert data["first_name"] == "Ivan"
    assert "id" in data
    assert "hashed_password" not in data


@pytest.mark.asyncio
async def test_register_duplicate_login(client: AsyncClient):
    payload = {"first_name": "A", "last_name": "B", "login": "dupuser", "password": "secret123"}
    resp1 = await client.post("/api/v1/auth/register", json=payload)
    assert resp1.status_code == 201
    resp2 = await client.post("/api/v1/auth/register", json=payload)
    assert resp2.status_code == 409


@pytest.mark.asyncio
async def test_login_and_me(client: AsyncClient):
    headers = await register_and_login(client, login="loginuser", password="secret123")

    me_resp = await client.get("/api/v1/auth/me", headers=headers)
    assert me_resp.status_code == 200
    me = me_resp.json()
    assert me["login"] == "loginuser"


@pytest.mark.asyncio
async def test_login_wrong_password(client: AsyncClient):
    await register_and_login(client, login="wrongpass", password="secret123")
    resp = await client.post("/api/v1/auth/login", json={"login": "wrongpass", "password": "bad"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_token(client: AsyncClient):
    reg = {"first_name": "T", "last_name": "U", "login": "refuser", "password": "secret123"}
    await client.post("/api/v1/auth/register", json=reg)
    login_resp = await client.post(
        "/api/v1/auth/login", json={"login": "refuser", "password": "secret123"}
    )
    assert login_resp.status_code == 200
    tokens = login_resp.json()
    assert "access_token" in tokens
    assert "refresh_token" in tokens

    refresh_resp = await client.post(
        "/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]}
    )
    assert refresh_resp.status_code == 200
    new_access = refresh_resp.json()["access_token"]
    assert new_access

    me_resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me_resp.status_code == 200


@pytest.mark.asyncio
async def test_refresh_with_invalid_token(client: AsyncClient):
    resp = await client.post("/api/v1/auth/refresh", json={"refresh_token": "not-a-token"})
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_change_password(client: AsyncClient):
    headers = await register_and_login(client, login="changepw", password="oldpassword")

    change_resp = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "oldpassword", "new_password": "newpassword123"},
        headers=headers,
    )
    assert change_resp.status_code == 200

    # Old password should fail.
    old_login = await client.post(
        "/api/v1/auth/login", json={"login": "changepw", "password": "oldpassword"}
    )
    assert old_login.status_code == 401

    # New password should work.
    new_login = await client.post(
        "/api/v1/auth/login", json={"login": "changepw", "password": "newpassword123"}
    )
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_change_password_wrong_current(client: AsyncClient):
    headers = await register_and_login(client, login="badchange", password="oldpassword")
    resp = await client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong", "new_password": "newpassword123"},
        headers=headers,
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_unauthorized_access(client: AsyncClient):
    resp = await client.get("/api/v1/tasks")
    assert resp.status_code == 401
