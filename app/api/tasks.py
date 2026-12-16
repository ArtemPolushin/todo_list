from datetime import datetime, timezone
from math import ceil
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUserDep, DbDep
from app.models.category import Category
from app.models.task import Task, TaskPriority, TaskStatus
from app.schemas.task import (
    TaskCreate,
    TaskListResponse,
    TaskRead,
    TaskStatusUpdate,
    TaskUpdate,
)

router = APIRouter(prefix="/tasks", tags=["Tasks"])


async def _get_owned_task(task_id: int, user_id: int, db: DbDep) -> Task:
    """Fetch a task owned by the user or raise 404."""
    result = await db.execute(
        select(Task)
        .options(selectinload(Task.category))
        .where(Task.id == task_id, Task.user_id == user_id)
    )
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return task


async def _validate_category(category_id: int | None, user_id: int, db: DbDep) -> None:
    """Ensure category exists and belongs to the current user."""
    if category_id is None:
        return
    result = await db.execute(
        select(Category.id).where(Category.id == category_id, Category.user_id == user_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Category not found")


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def create_task(payload: TaskCreate, current_user: CurrentUserDep, db: DbDep) -> Task:
    """Create a new task for the current user."""
    await _validate_category(payload.category_id, current_user.id, db)

    task = Task(
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        category_id=payload.category_id,
        priority=payload.priority,
        due_date=payload.due_date,
        status=TaskStatus.PENDING,
        user_id=current_user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    # Reload with category relationship.
    return await _get_owned_task(task.id, current_user.id, db)


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    current_user: CurrentUserDep,
    db: DbDep,
    status_filter: TaskStatus | None = Query(None, alias="status", description="Filter by status"),
    category_id: int | None = Query(None, ge=1, description="Filter by category ID"),
    priority: TaskPriority | None = Query(None, description="Filter by priority"),
    search: str | None = Query(
        None, min_length=1, max_length=200, description="Search in title/description"
    ),
    due_before: datetime | None = Query(None, description="Tasks due before this datetime"),
    due_after: datetime | None = Query(None, description="Tasks due after this datetime"),
    sort_by: Literal["created_at", "due_date", "priority", "status", "title"] = Query(
        "created_at", description="Sort field"
    ),
    order: Literal["asc", "desc"] = Query("desc", description="Sort order"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
) -> TaskListResponse:
    """List tasks with filters, sorting and pagination."""
    filters = [Task.user_id == current_user.id]
    if status_filter is not None:
        filters.append(Task.status == status_filter)
    if category_id is not None:
        filters.append(Task.category_id == category_id)
    if priority is not None:
        filters.append(Task.priority == priority)
    if search:
        pattern = f"%{search.strip()}%"
        filters.append(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    if due_before is not None:
        filters.append(Task.due_date.is_not(None))
        filters.append(Task.due_date <= due_before)
    if due_after is not None:
        filters.append(Task.due_date.is_not(None))
        filters.append(Task.due_date >= due_after)

    # Total count for pagination.
    count_query = select(func.count()).select_from(Task).where(*filters)
    total = (await db.execute(count_query)).scalar_one()

    # Sorting.
    sort_columns = {
        "created_at": Task.created_at,
        "due_date": Task.due_date,
        "priority": Task.priority,
        "status": Task.status,
        "title": Task.title,
    }
    sort_column = sort_columns[sort_by]
    sort_expr = sort_column.asc() if order == "asc" else sort_column.desc()
    # Secondary sort for stable ordering.
    secondary = Task.id.desc()

    offset = (page - 1) * page_size
    query = (
        select(Task)
        .options(selectinload(Task.category))
        .where(*filters)
        .order_by(sort_expr, secondary)
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(query)
    items = list(result.scalars().all())

    pages = ceil(total / page_size) if total else 1
    return TaskListResponse(
        items=[TaskRead.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/{task_id}", response_model=TaskRead)
async def get_task(task_id: int, current_user: CurrentUserDep, db: DbDep) -> Task:
    """Get a task by ID."""
    return await _get_owned_task(task_id, current_user.id, db)


@router.put("/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: int, payload: TaskUpdate, current_user: CurrentUserDep, db: DbDep
) -> Task:
    """Fully/partially update a task."""
    task = await _get_owned_task(task_id, current_user.id, db)

    update_data = payload.model_dump(exclude_unset=True)
    if "category_id" in update_data:
        await _validate_category(update_data["category_id"], current_user.id, db)

    # Handle status transition side effects.
    if "status" in update_data:
        new_status = update_data["status"]
        if new_status == TaskStatus.COMPLETED and task.status != TaskStatus.COMPLETED:
            task.completed_at = datetime.now(timezone.utc)
            # If actual_minutes not provided explicitly, estimate from creation time.
            if "actual_minutes" not in update_data or update_data["actual_minutes"] is None:
                delta = datetime.now(timezone.utc) - task.created_at
                minutes = max(1, int(delta.total_seconds() // 60))
                # Cap auto-estimate to avoid absurd values for very old tasks.
                task.actual_minutes = min(minutes, 60 * 24 * 14)
        elif new_status == TaskStatus.PENDING:
            task.completed_at = None

    for field, value in update_data.items():
        if field == "title" and isinstance(value, str):
            value = value.strip()
        if field == "description" and isinstance(value, str):
            value = value.strip()
        setattr(task, field, value)

    db.add(task)
    await db.commit()
    return await _get_owned_task(task.id, current_user.id, db)


@router.patch("/{task_id}/status", response_model=TaskRead)
async def update_task_status(
    task_id: int,
    payload: TaskStatusUpdate,
    current_user: CurrentUserDep,
    db: DbDep,
) -> Task:
    """Update only the task status (convenience endpoint)."""
    task = await _get_owned_task(task_id, current_user.id, db)

    if payload.status == TaskStatus.COMPLETED and task.status != TaskStatus.COMPLETED:
        task.completed_at = datetime.now(timezone.utc)
        if payload.actual_minutes is not None:
            task.actual_minutes = payload.actual_minutes
        elif task.actual_minutes is None:
            delta = datetime.now(timezone.utc) - task.created_at
            minutes = max(1, int(delta.total_seconds() // 60))
            task.actual_minutes = min(minutes, 60 * 24 * 14)
    elif payload.status == TaskStatus.PENDING:
        task.completed_at = None
        # Keep actual_minutes as historical record if already set.

    task.status = payload.status
    db.add(task)
    await db.commit()
    return await _get_owned_task(task.id, current_user.id, db)


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(task_id: int, current_user: CurrentUserDep, db: DbDep) -> Response:
    """Delete a task."""
    task = await _get_owned_task(task_id, current_user.id, db)
    await db.delete(task)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
