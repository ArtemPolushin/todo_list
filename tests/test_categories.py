import pytest
from httpx import AsyncClient

from tests.conftest import register_and_login


@pytest.mark.asyncio
async def test_category_crud(client: AsyncClient):
    headers = await register_and_login(client, login="catuser")

    create_resp = await client.post("/api/v1/categories", json={"name": "Work"}, headers=headers)
    assert create_resp.status_code == 201
    category = create_resp.json()
    assert category["name"] == "Work"
    cat_id = category["id"]

    list_resp = await client.get("/api/v1/categories", headers=headers)
    assert list_resp.status_code == 200
    assert any(c["id"] == cat_id for c in list_resp.json())

    get_resp = await client.get(f"/api/v1/categories/{cat_id}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Work"

    upd_resp = await client.put(
        f"/api/v1/categories/{cat_id}", json={"name": "Office"}, headers=headers
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["name"] == "Office"

    del_resp = await client.delete(f"/api/v1/categories/{cat_id}", headers=headers)
    assert del_resp.status_code == 204

    get_again = await client.get(f"/api/v1/categories/{cat_id}", headers=headers)
    assert get_again.status_code == 404


@pytest.mark.asyncio
async def test_duplicate_category(client: AsyncClient):
    headers = await register_and_login(client, login="dupcat")
    await client.post("/api/v1/categories", json={"name": "Home"}, headers=headers)
    resp = await client.post("/api/v1/categories", json={"name": "home"}, headers=headers)
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_category_isolation_between_users(client: AsyncClient):
    headers_a = await register_and_login(client, login="user_a")
    headers_b = await register_and_login(client, login="user_b")

    cat_resp = await client.post("/api/v1/categories", json={"name": "Private"}, headers=headers_a)
    cat_id = cat_resp.json()["id"]

    resp_b = await client.get(f"/api/v1/categories/{cat_id}", headers=headers_b)
    assert resp_b.status_code == 404


@pytest.mark.asyncio
async def test_invalid_category_payload(client: AsyncClient):
    headers = await register_and_login(client, login="invalidcat")
    resp = await client.post("/api/v1/categories", json={"name": ""}, headers=headers)
    assert resp.status_code == 422
