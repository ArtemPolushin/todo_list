"""End-to-end test scenario (can be run directly with: python examples/e2e_test.py).

Flow: register -> login -> create category -> create tasks -> filter/sort/paginate
-> complete task -> update -> delete.
Uses an isolated SQLite database and httpx ASGI transport.
"""

import asyncio
import os
import sys
from pathlib import Path

# Ensure the project root is importable when running this script directly.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./e2e_todo.db"
os.environ["SECRET_KEY"] = "e2e-secret"

from asgi_lifespan import LifespanManager  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.main import app  # noqa: E402


async def main():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with LifespanManager(app):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://e2e") as c:
            # 1. Register
            r = await c.post(
                "/api/v1/auth/register",
                json={
                    "first_name": "E2E",
                    "last_name": "Runner",
                    "login": "e2euser",
                    "password": "e2epassword",
                },
            )
            assert r.status_code == 201, r.text

            # 2. Login
            r = await c.post(
                "/api/v1/auth/login",
                json={"login": "e2euser", "password": "e2epassword"},
            )
            assert r.status_code == 200
            token = r.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            # 3. Category
            r = await c.post("/api/v1/categories", json={"name": "E2E"}, headers=headers)
            assert r.status_code == 201
            cat_id = r.json()["id"]

            # 4. Tasks
            for i, priority in enumerate(["low", "medium", "high"]):
                r = await c.post(
                    "/api/v1/tasks",
                    json={"title": f"Task {i}", "category_id": cat_id, "priority": priority},
                    headers=headers,
                )
                assert r.status_code == 201
                task_id = r.json()["id"]
                if i == 0:
                    await c.patch(
                        f"/api/v1/tasks/{task_id}/status",
                        json={"status": "completed", "actual_minutes": 90},
                        headers=headers,
                    )

            # 5. Filters / pagination
            r = await c.get(
                f"/api/v1/tasks?category_id={cat_id}&page=1&page_size=2&sort_by=priority&order=asc",
                headers=headers,
            )
            assert r.status_code == 200
            assert r.json()["total"] == 3
            assert len(r.json()["items"]) == 2

            # 6. Update + delete
            tasks = (await c.get("/api/v1/tasks", headers=headers)).json()["items"]
            last = tasks[-1]
            r = await c.put(
                f"/api/v1/tasks/{last['id']}", json={"title": "Updated E2E"}, headers=headers
            )
            assert r.status_code == 200
            r = await c.delete(f"/api/v1/tasks/{last['id']}", headers=headers)
            assert r.status_code == 204

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()
    print("E2E scenario passed successfully.")


if __name__ == "__main__":
    asyncio.run(main())
