from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient

from tests.conftest import register_and_login


async def make_task(client: AsyncClient, headers: dict[str, str], **overrides):
    payload = {"title": "Task", "description": "Description", "priority": "medium"}
    payload.update(overrides)
    resp = await client.post("/api/v1/tasks", json=payload, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


@pytest.mark.asyncio
async def test_task_crud(client: AsyncClient):
    headers = await register_and_login(client, login="taskuser")
    task = await make_task(client, headers, title="First task")
    task_id = task["id"]
    assert task["status"] == "pending"
    assert task["priority"] == "medium"

    got = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert got.status_code == 200
    assert got.json()["title"] == "First task"

    upd = await client.put(
        f"/api/v1/tasks/{task_id}",
        json={"title": "Updated", "description": "New desc", "priority": "high"},
        headers=headers,
    )
    assert upd.status_code == 200
    assert upd.json()["title"] == "Updated"
    assert upd.json()["priority"] == "high"

    deleted = await client.delete(f"/api/v1/tasks/{task_id}", headers=headers)
    assert deleted.status_code == 204
    got_again = await client.get(f"/api/v1/tasks/{task_id}", headers=headers)
    assert got_again.status_code == 404


@pytest.mark.asyncio
async def test_status_change(client: AsyncClient):
    headers = await register_and_login(client, login="statususer")
    task = await make_task(client, headers)
    task_id = task["id"]

    resp = await client.patch(
        f"/api/v1/tasks/{task_id}/status",
        json={"status": "completed", "actual_minutes": 45},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "completed"
    assert data["actual_minutes"] == 45
    assert data["completed_at"] is not None

    # Reverse status
    resp2 = await client.patch(
        f"/api/v1/tasks/{task_id}/status", json={"status": "pending"}, headers=headers
    )
    assert resp2.status_code == 200
    assert resp2.json()["status"] == "pending"
    assert resp2.json()["completed_at"] is None


@pytest.mark.asyncio
async def test_filters_and_pagination(client: AsyncClient):
    headers = await register_and_login(client, login="filteruser")

    cat1 = await client.post("/api/v1/categories", json={"name": "Work"}, headers=headers)
    cat2 = await client.post("/api/v1/categories", json={"name": "Home"}, headers=headers)
    c1, c2 = cat1.json()["id"], cat2.json()["id"]

    now = datetime.now(timezone.utc)
    await make_task(
        client,
        headers,
        title="A",
        category_id=c1,
        priority="high",
        status=None,
        due_date=(now + timedelta(days=1)).isoformat(),
    )
    # Create tasks then mark one completed.
    t2 = await make_task(client, headers, title="B", category_id=c1, priority="low")
    t3 = await make_task(client, headers, title="C", category_id=c2, priority="high")

    await client.patch(
        f"/api/v1/tasks/{t2['id']}/status",
        json={"status": "completed", "actual_minutes": 30},
        headers=headers,
    )

    # Filter by status
    r = await client.get("/api/v1/tasks?status=completed", headers=headers)
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["title"] == "B"

    # Filter by category
    r = await client.get(f"/api/v1/tasks?category_id={c2}", headers=headers)
    assert r.status_code == 200
    assert r.json()["total"] == 1
    assert r.json()["items"][0]["title"] == "C"

    # Filter by priority
    r = await client.get("/api/v1/tasks?priority=high", headers=headers)
    assert r.json()["total"] == 2

    # Search
    r = await client.get("/api/v1/tasks?search=A", headers=headers)
    assert r.json()["total"] == 1

    # Pagination
    r = await client.get("/api/v1/tasks?page=1&page_size=2", headers=headers)
    data = r.json()
    assert data["total"] == 3
    assert data["pages"] == 2
    assert len(data["items"]) == 2

    r2 = await client.get("/api/v1/tasks?page=2&page_size=2", headers=headers)
    assert len(r2.json()["items"]) == 1

    # Sorting
    r3 = await client.get("/api/v1/tasks?sort_by=title&order=asc", headers=headers)
    assert [item["title"] for item in r3.json()["items"]] == ["A", "B", "C"]


@pytest.mark.asyncio
async def test_invalid_category_on_task(client: AsyncClient):
    headers = await register_and_login(client, login="badcat")
    resp = await client.post(
        "/api/v1/tasks", json={"title": "X", "category_id": 9999}, headers=headers
    )
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_validation_errors(client: AsyncClient):
    headers = await register_and_login(client, login="validation")
    resp = await client.post("/api/v1/tasks", json={"title": ""}, headers=headers)
    assert resp.status_code == 422

    resp = await client.post(
        "/api/v1/tasks", json={"title": "Ok", "priority": "ultra"}, headers=headers
    )
    assert resp.status_code == 422

    resp = await client.get("/api/v1/tasks?page=0", headers=headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_task_isolation(client: AsyncClient):
    h1 = await register_and_login(client, login="taskiso1")
    h2 = await register_and_login(client, login="taskiso2")
    task = await make_task(client, h1, title="Secret")

    r = await client.get(f"/api/v1/tasks/{task['id']}", headers=h2)
    assert r.status_code == 404

    r = await client.put(f"/api/v1/tasks/{task['id']}", json={"title": "Hacked"}, headers=h2)
    assert r.status_code == 404

    r = await client.delete(f"/api/v1/tasks/{task['id']}", headers=h2)
    assert r.status_code == 404

    r = await client.get("/api/v1/tasks", headers=h2)
    assert r.json()["total"] == 0
