from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserBase(BaseModel):
    """Shared user fields."""

    first_name: str = Field(..., min_length=1, max_length=100, examples=["Ivan"])
    last_name: str = Field(..., min_length=1, max_length=100, examples=["Ivanov"])
    login: str = Field(
        ..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$", examples=["ivan_ivanov"]
    )


class UserCreate(UserBase):
    """Payload for user registration."""

    password: str = Field(..., min_length=6, max_length=128, examples=["mypassword123"])


class UserUpdate(BaseModel):
    """Payload for updating user profile (partial)."""

    first_name: str | None = Field(None, min_length=1, max_length=100)
    last_name: str | None = Field(None, min_length=1, max_length=100)


class UserRead(UserBase):
    """User data returned to clients."""

    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PasswordChange(BaseModel):
    """Payload for changing the current user's password."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=6, max_length=128)
