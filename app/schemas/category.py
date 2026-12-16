from pydantic import BaseModel, ConfigDict, Field


class CategoryBase(BaseModel):
    """Shared category fields."""

    name: str = Field(..., min_length=1, max_length=100, examples=["Work"])


class CategoryCreate(CategoryBase):
    """Payload for creating a category."""

    pass


class CategoryUpdate(BaseModel):
    """Payload for updating a category."""

    name: str = Field(..., min_length=1, max_length=100)


class CategoryRead(CategoryBase):
    """Category data returned to clients."""

    id: int
    user_id: int

    model_config = ConfigDict(from_attributes=True)
