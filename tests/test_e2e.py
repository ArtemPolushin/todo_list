"""Pytest-based end-to-end scenario covering the full user journey."""

import pytest
from httpx import AsyncClient

from tests.conftest import register_and_login


@pytest.mark.asyncio
async def test_full_e2e_journey(client: AsyncClient):
    """Register, login, create category/tasks, complete one, filter, update, delete."""
    headers = await register_and_login(client, login="e2e_journey", password="journey123")

    # Category
    cat = await client.post("/api/v1/categories", json={"name": "E2E Work"}, headers=headers)
    assert cat.status_code == 201
    cat_id = cat.json()["id"]

    # Tasks
    task_ids = []
    for i, priority in enumerate(("low", "medium", "high")):
        created = await client.post(
            "/api/v1/tasks",
            json={"title": f"Journey task {i}", "category_id": cat_id, "priority": priority},
            headers=headers,
        )
        assert created.status_code == 201
        task_ids.append(created.json()["id"])

    # Complete first task
    completed = await client.patch(
        f"/api/v1/tasks/{task_ids[0]}/status",
        json={"status": "completed", "actual_minutes": 75},
        headers=headers,
    )
    assert completed.status_code == 200
    assert completed.json()["status"] == "completed"

    # Filter completed tasks
    filtered = await client.get("/api/v1/tasks?status=completed", headers=headers)
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Sort + paginate
    sorted_resp = await client.get(
        f"/api/v1/tasks?category_id={cat_id}&sort_by=priority&order=asc&page=1&page_size=2",
        headers=headers,
    )
    assert sorted_resp.status_code == 200
    data = sorted_resp.json()
    assert data["total"] == 3
    assert data["pages"] == 2
    assert len(data["items"]) == 2

    # Update and delete
    upd = await client.put(
        f"/api/v1/tasks/{task_ids[-1]}", json={"title": "Final title"}, headers=headers
    )
    assert upd.status_code == 200
    deleted = await client.delete(f"/api/v1/tasks/{task_ids[-1]}", headers=headers)
    assert deleted.status_code == 204
    assert (await client.get(f"/api/v1/tasks/{task_ids[-1]}", headers=headers)).status_code == 404
