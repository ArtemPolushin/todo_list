from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.task import TaskPriority, TaskStatus
from app.schemas.category import CategoryRead


class TaskBase(BaseModel):
    """Shared task fields."""

    title: str = Field(..., min_length=1, max_length=200, examples=["Write report"])
    description: str | None = Field(None, max_length=5000, examples=["Prepare quarterly report"])
    category_id: int | None = Field(None, ge=1, examples=[1])
    priority: TaskPriority = Field(default=TaskPriority.MEDIUM)
    due_date: datetime | None = Field(None, examples=["2026-12-31T18:00:00Z"])


class TaskCreate(TaskBase):
    """Payload for creating a task."""

    pass


class TaskUpdate(BaseModel):
    """Payload for partial task update."""

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)
    category_id: int | None = Field(None, ge=1)
    priority: TaskPriority | None = None
    due_date: datetime | None = None
    status: TaskStatus | None = None
    actual_minutes: int | None = Field(None, ge=1, le=100000)


class TaskStatusUpdate(BaseModel):
    """Payload for changing task status only."""

    status: TaskStatus
    actual_minutes: int | None = Field(
        None,
        ge=1,
        le=100000,
        description="Actual minutes spent (optional).",
    )


class TaskRead(BaseModel):
    """Task data returned to clients."""

    id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: datetime | None
    actual_minutes: int | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    category_id: int | None
    user_id: int
    category: CategoryRead | None = None

    model_config = ConfigDict(from_attributes=True)


class TaskListResponse(BaseModel):
    """Paginated list of tasks."""

    items: list[TaskRead]
    total: int
    page: int
    page_size: int
    pages: int
